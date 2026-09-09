"""
Hybrid Storage Engine: Dense Vector Store + Vectorless Structural Outline Index.
Provides InMemoryStore with cosine vector search and outline reasoning, with resilient PgVector support.
"""

from typing import List, Dict, Any, Optional, Tuple
import re
import json
import psycopg2
from psycopg2.extras import RealDictCursor
from agentic_rag.contracts import Chunk, Document, OutlineNode, RetrievalMatch
from agentic_rag.embeddings import cosine_similarity, get_embedding
from agentic_rag.config import settings


class InMemoryStore:
    """In-memory Vector & Structural Document Store."""

    def __init__(self):
        self.documents: Dict[str, Document] = {}
        self.records: List[Dict[str, Any]] = []  # [{chunk_id, doc_id, chunk, embedding, section_path}]
        self.current_doc_id: Optional[str] = None

    def add_document(self, document: Document):
        """Store document metadata and outline tree."""
        self.documents[document.doc_id] = document
        self.current_doc_id = document.doc_id

    def add_chunks(self, chunks: List[Chunk]):
        """Store chunk records and generate embeddings if not already present."""
        for chunk in chunks:
            if chunk.embedding is None:
                chunk.embedding = get_embedding(f"{chunk.heading}\n{chunk.text}")

            record = {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "chunk": chunk,
                "embedding": chunk.embedding,
                "section_path": chunk.section_path,
                "heading": chunk.heading,
                "text": chunk.text,
            }
            # Avoid duplicates
            self.records = [r for r in self.records if r["chunk_id"] != chunk.chunk_id]
            self.records.append(record)

    def search_vector(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        top_k: int = 5,
        min_score: float = 0.05,
    ) -> List[RetrievalMatch]:
        """Dense semantic vector similarity search against all stored chunks."""
        if not self.records:
            return []

        if query_embedding is None:
            query_embedding = get_embedding(query)

        scored: List[Tuple[float, Dict[str, Any]]] = []
        for record in self.records:
            sim = cosine_similarity(query_embedding, record["embedding"])
            if sim >= min_score:
                scored.append((sim, record))

        scored.sort(key=lambda x: x[0], reverse=True)
        top_matches = scored[:top_k]

        results = []
        for rank, (score, rec) in enumerate(top_matches, start=1):
            chunk: Chunk = rec["chunk"]
            results.append(
                RetrievalMatch(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    section_path=chunk.section_path,
                    heading=chunk.heading,
                    source_type="vector",
                    score=round(float(score), 4),
                    rank=rank,
                    reason=f"Dense vector cosine similarity match: {score:.3f}",
                )
            )
        return results

    def search_structure(self, query: str, top_k: int = 5) -> List[RetrievalMatch]:
        """
        Vectorless structural outline search over the JSON tree.
        Resolves queries targeting specific sections, numbered headings, parent/child branches,
        or outline keywords.
        """
        if not self.records or not self.current_doc_id:
            return []

        doc = self.documents.get(self.current_doc_id)
        if not doc or not doc.outline:
            return self._search_section_paths_fallback(query, top_k)

        query_clean = query.lower()
        query_terms = set(re.findall(r"\b\w{3,}\b", query_clean))

        sec_match = re.search(r"\b(section|sec|unit|chapter|part)\s*([0-9ivx]+)\b", query_clean)
        target_sec_num = sec_match.group(2) if sec_match else None

        scored_nodes: List[Tuple[float, OutlineNode]] = []
        for node in doc.outline:
            score = 0.0
            heading_lower = node.heading.lower()
            path_lower = node.section_path.lower()

            if target_sec_num:
                if re.search(rf"\b{target_sec_num}\b", heading_lower) or re.search(rf"\b{target_sec_num}\b", path_lower):
                    score += 5.0

            heading_terms = set(re.findall(r"\b\w{3,}\b", heading_lower))
            overlap = len(query_terms.intersection(heading_terms))
            if overlap > 0:
                score += overlap * 2.0

            path_terms = set(re.findall(r"\b\w{3,}\b", path_lower))
            path_overlap = len(query_terms.intersection(path_terms))
            if path_overlap > 0:
                score += path_overlap * 1.0

            if score > 0:
                score += (5 - min(node.level, 4)) * 0.2
                scored_nodes.append((score, node))

        scored_nodes.sort(key=lambda x: x[0], reverse=True)

        matched_chunks: List[RetrievalMatch] = []
        seen_chunk_ids = set()
        rank = 1

        for node_score, node in scored_nodes:
            for rec in self.records:
                chunk: Chunk = rec["chunk"]
                if chunk.chunk_id in seen_chunk_ids:
                    continue

                if node.section_path in chunk.section_path or chunk.section_path in node.section_path or (node.heading and node.heading.lower() in chunk.heading.lower()):
                    seen_chunk_ids.add(chunk.chunk_id)
                    matched_chunks.append(
                        RetrievalMatch(
                            chunk_id=chunk.chunk_id,
                            text=chunk.text,
                            section_path=chunk.section_path,
                            heading=chunk.heading,
                            source_type="vectorless",
                            score=round(float(node_score), 4),
                            rank=rank,
                            reason=f"Vectorless outline path matched heading '{node.heading}' (Level {node.level})",
                        )
                    )
                    rank += 1
                    if len(matched_chunks) >= top_k:
                        break
            if len(matched_chunks) >= top_k:
                break

        return matched_chunks

    def _search_section_paths_fallback(self, query: str, top_k: int = 5) -> List[RetrievalMatch]:
        """Fallback when outline object is sparse."""
        query_terms = set(re.findall(r"\b\w{3,}\b", query.lower()))
        scored: List[Tuple[float, Dict[str, Any]]] = []

        for rec in self.records:
            path_terms = set(re.findall(r"\b\w{3,}\b", rec["section_path"].lower()))
            overlap = len(query_terms.intersection(path_terms))
            if overlap > 0:
                scored.append((float(overlap), rec))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for rank, (score, rec) in enumerate(scored[:top_k], start=1):
            chunk: Chunk = rec["chunk"]
            results.append(
                RetrievalMatch(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    section_path=chunk.section_path,
                    heading=chunk.heading,
                    source_type="vectorless",
                    score=round(score, 4),
                    rank=rank,
                    reason=f"Vectorless breadcrumb term match: {chunk.section_path}",
                )
            )
        return results

    def get_chunk(self, chunk_id: str) -> Optional[Chunk]:
        """Retrieve chunk object by ID."""
        for rec in self.records:
            if rec["chunk_id"] == chunk_id:
                return rec["chunk"]
        return None

    def get_status(self) -> Dict[str, Any]:
        """Return store metadata and health status."""
        current_doc = self.documents.get(self.current_doc_id) if self.current_doc_id else None
        return {
            "has_data": len(self.records) > 0,
            "chunk_count": len(self.records),
            "document_count": len(self.documents),
            "current_document": current_doc.title if current_doc else None,
            "current_filename": current_doc.filename if current_doc else None,
            "current_doc_id": self.current_doc_id,
            "store_type": "in_memory",
        }

    def clear(self):
        """Clear all stored documents and chunks."""
        self.documents.clear()
        self.records.clear()
        self.current_doc_id = None


class PgVectorStore:
    """
    Production PostgreSQL + pgvector Storage Engine.
    Fully compatible with Supabase, AWS RDS, Neon, and local PostgreSQL.
    Resilient to serverless connection cycles and network retries.
    """

    def __init__(self):
        self._conn = None
        self._connect()
        self._initialize_schema()

    def _connect(self):
        """Establish connection to PostgreSQL/Supabase database."""
        if settings.database_url and len(settings.database_url.strip()) > 0:
            self._conn = psycopg2.connect(
                settings.database_url,
                connect_timeout=10,
                sslmode=settings.pgvector_sslmode if "sslmode" not in settings.database_url else None
            )
        else:
            self._conn = psycopg2.connect(
                host=settings.pgvector_host,
                port=settings.pgvector_port,
                dbname=settings.pgvector_db,
                user=settings.pgvector_user,
                password=settings.pgvector_password,
                sslmode=settings.pgvector_sslmode,
                connect_timeout=10,
            )
        self._conn.autocommit = True

    def _ensure_connection(self):
        """Ensure active connection or reconnect."""
        try:
            if self._conn is None or self._conn.closed != 0:
                self._connect()
            else:
                # Perform a quick ping
                with self._conn.cursor() as cur:
                    cur.execute("SELECT 1;")
        except Exception:
            self._connect()

    def _initialize_schema(self):
        """Create pgvector extension and document/chunk tables."""
        try:
            self._ensure_connection()
            with self._conn.cursor() as cur:
                # Enable vector extension if permitted
                try:
                    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
                except Exception:
                    pass

                # Create documents table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS documents (
                        doc_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        filename TEXT NOT NULL,
                        file_type TEXT NOT NULL,
                        outline JSONB,
                        char_count INT,
                        metadata JSONB,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)

                # Create chunks table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS chunks (
                        chunk_id TEXT PRIMARY KEY,
                        doc_id TEXT REFERENCES documents(doc_id) ON DELETE CASCADE,
                        section_path TEXT NOT NULL,
                        heading TEXT,
                        text TEXT NOT NULL,
                        token_count INT,
                        embedding vector(384),
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)

                # Create vector cosine similarity index
                try:
                    cur.execute("""
                        CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw 
                        ON chunks USING hnsw (embedding vector_cosine_ops);
                    """)
                except Exception:
                    pass
        except Exception as e:
            print(f"[PgVector Warning] Schema initialization notice: {e}")

    def add_document(self, document: Document):
        """Insert or update document record with JSONB outline tree."""
        self._ensure_connection()
        outline_json = json.dumps([n.model_dump() for n in document.outline])
        meta_json = json.dumps(document.metadata)

        with self._conn.cursor() as cur:
            cur.execute("""
                INSERT INTO documents (doc_id, title, filename, file_type, outline, char_count, metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE SET
                    title = EXCLUDED.title,
                    filename = EXCLUDED.filename,
                    file_type = EXCLUDED.file_type,
                    outline = EXCLUDED.outline,
                    char_count = EXCLUDED.char_count,
                    metadata = EXCLUDED.metadata;
            """, (
                document.doc_id,
                document.title,
                document.filename,
                document.file_type,
                outline_json,
                len(document.normalized_text),
                meta_json,
            ))

    def add_chunks(self, chunks: List[Chunk]):
        """Batch insert or update chunk embeddings."""
        self._ensure_connection()
        for c in chunks:
            if c.embedding is None:
                c.embedding = get_embedding(f"{c.heading}\n{c.text}")

        with self._conn.cursor() as cur:
            for chunk in chunks:
                emb_str = "[" + ",".join(str(f) for f in chunk.embedding) + "]"
                cur.execute("""
                    INSERT INTO chunks (chunk_id, doc_id, section_path, heading, text, token_count, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        section_path = EXCLUDED.section_path,
                        heading = EXCLUDED.heading,
                        text = EXCLUDED.text,
                        token_count = EXCLUDED.token_count,
                        embedding = EXCLUDED.embedding;
                """, (
                    chunk.chunk_id,
                    chunk.doc_id,
                    chunk.section_path,
                    chunk.heading,
                    chunk.text,
                    chunk.token_count,
                    emb_str,
                ))

    def search_vector(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        top_k: int = 5,
        min_score: float = 0.05,
    ) -> List[RetrievalMatch]:
        """Dense semantic vector similarity search via pgvector cosine distance."""
        self._ensure_connection()
        if query_embedding is None:
            query_embedding = get_embedding(query)

        emb_str = "[" + ",".join(str(f) for f in query_embedding) + "]"

        with self._conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    chunk_id, 
                    section_path, 
                    heading, 
                    text, 
                    (1.0 - (embedding <=> %s::vector)) AS score
                FROM chunks
                WHERE (1.0 - (embedding <=> %s::vector)) >= %s
                ORDER BY embedding <=> %s::vector ASC
                LIMIT %s;
            """, (emb_str, emb_str, min_score, emb_str, top_k))
            rows = cur.fetchall()

        results = []
        for rank, row in enumerate(rows, start=1):
            score = float(row["score"])
            results.append(
                RetrievalMatch(
                    chunk_id=row["chunk_id"],
                    text=row["text"],
                    section_path=row["section_path"],
                    heading=row["heading"] or "",
                    source_type="vector",
                    score=round(score, 4),
                    rank=rank,
                    reason=f"pgvector Cosine Similarity: {score:.3f}",
                )
            )
        return results

    def search_structure(self, query: str, top_k: int = 5) -> List[RetrievalMatch]:
        """
        Vectorless structural outline search over Postgres documents and chunks.
        Performs breadcrumb matching and outline tree hierarchy lookup.
        """
        self._ensure_connection()
        query_clean = query.lower()
        terms = re.findall(r"\b\w{3,}\b", query_clean)[:5]
        if not terms:
            terms = [query_clean]

        like_clauses = " OR ".join(["LOWER(section_path) LIKE %s" for _ in terms])
        like_params = [f"%{t}%" for t in terms]

        with self._conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = f"""
                SELECT chunk_id, section_path, heading, text
                FROM chunks
                WHERE {like_clauses}
                LIMIT %s;
            """
            cur.execute(sql, (*like_params, top_k))
            rows = cur.fetchall()

        results = []
        for rank, row in enumerate(rows, start=1):
            results.append(
                RetrievalMatch(
                    chunk_id=row["chunk_id"],
                    text=row["text"],
                    section_path=row["section_path"],
                    heading=row["heading"] or "",
                    source_type="vectorless",
                    score=0.90 - (rank * 0.05),
                    rank=rank,
                    reason=f"Vectorless Breadcrumb match: {row['section_path']}",
                )
            )
        return results

    def get_chunk(self, chunk_id: str) -> Optional[Chunk]:
        """Retrieve chunk object by ID."""
        self._ensure_connection()
        with self._conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM chunks WHERE chunk_id = %s;", (chunk_id,))
            row = cur.fetchone()
            if row:
                return Chunk(
                    chunk_id=row["chunk_id"],
                    doc_id=row["doc_id"],
                    section_path=row["section_path"],
                    heading=row["heading"] or "",
                    text=row["text"],
                    token_count=row["token_count"] or len(row["text"].split()),
                )
        return None

    def get_status(self) -> Dict[str, Any]:
        """Return store metadata and health status from PostgreSQL."""
        try:
            self._ensure_connection()
            with self._conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM chunks;")
                chunk_count = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*), MAX(title), MAX(filename), MAX(doc_id) FROM documents;")
                doc_stats = cur.fetchone()
                doc_count = doc_stats[0]
                curr_title = doc_stats[1]
                curr_file = doc_stats[2]
                curr_id = doc_stats[3]

            return {
                "has_data": chunk_count > 0,
                "chunk_count": chunk_count,
                "document_count": doc_count,
                "current_document": curr_title,
                "current_filename": curr_file,
                "current_doc_id": curr_id,
                "store_type": "supabase_pgvector",
            }
        except Exception as e:
            return {
                "has_data": False,
                "chunk_count": 0,
                "document_count": 0,
                "current_document": None,
                "current_filename": None,
                "current_doc_id": None,
                "store_type": "supabase_pgvector (offline)",
                "error": str(e),
            }

    def clear(self):
        """Clear all stored documents and chunks."""
        self._ensure_connection()
        with self._conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE documents CASCADE;")
            cur.execute("TRUNCATE TABLE chunks CASCADE;")


# Global singleton instance
_GLOBAL_STORE = None


def get_store():
    """Retrieve global store instance (PgVectorStore if configured, else InMemoryStore)."""
    global _GLOBAL_STORE
    if settings.use_pgvector:
        try:
            if _GLOBAL_STORE is None or not isinstance(_GLOBAL_STORE, PgVectorStore):
                _GLOBAL_STORE = PgVectorStore()
            return _GLOBAL_STORE
        except Exception as e:
            print(f"[Store Warning] Failed to connect to pgvector database: {e}. Falling back to InMemoryStore.")
            if _GLOBAL_STORE is None or not isinstance(_GLOBAL_STORE, InMemoryStore):
                _GLOBAL_STORE = InMemoryStore()
            return _GLOBAL_STORE

    if _GLOBAL_STORE is None or not isinstance(_GLOBAL_STORE, InMemoryStore):
        _GLOBAL_STORE = InMemoryStore()
    return _GLOBAL_STORE
