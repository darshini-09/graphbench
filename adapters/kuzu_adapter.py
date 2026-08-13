"""
Kuzu is an embedded graph database — it runs inside this Python process
against a local directory, with no server to connect to. Included as the
'self-hosted / embedded architecture' point of comparison against the
managed cloud platforms. It uses its own Cypher dialect, close enough to
openCypher that the queries below read almost identically to the Bolt
adapter's, with schema declared up front (Kuzu is more strongly typed).
"""
import os
import shutil
import time
import kuzu
from adapters.base import GraphAdapter, LoadStats


class KuzuAdapter(GraphAdapter):
    def __init__(self, db_path):
        self.name = "Kuzu (embedded)"
        self._db_path = db_path
        self._db = None
        self._conn = None

    def connect(self):
        os.makedirs(self._db_path, exist_ok=True)
        self._db = kuzu.Database(self._db_path)
        self._conn = kuzu.Connection(self._db)
        try:
            self._conn.execute("CREATE NODE TABLE User(id INT64, country STRING, visits INT64, PRIMARY KEY(id))")
            self._conn.execute("CREATE REL TABLE FRIEND(FROM User TO User)")
        except RuntimeError:
            pass  # tables already exist from a previous run

    def close(self):
        pass

    def clear(self):
        shutil.rmtree(self._db_path, ignore_errors=True)
        self.connect()

    def load_graph(self, nodes, edges, batch_size=2000):
        start = time.perf_counter()

        for i in range(0, len(nodes), batch_size):
            batch = [{"id": n[0], "country": n[1]} for n in nodes[i:i + batch_size]]
            self._conn.execute(
                "UNWIND $rows AS row MERGE (u:User {id: row.id}) SET u.country = row.country, u.visits = 0",
                {"rows": batch},
            )

        for i in range(0, len(edges), batch_size):
            batch = [{"src": e[0], "dst": e[1]} for e in edges[i:i + batch_size]]
            self._conn.execute(
                """UNWIND $rows AS row
                   MATCH (a:User {id: row.src}), (b:User {id: row.dst})
                   MERGE (a)-[:FRIEND]->(b)""",
                {"rows": batch},
            )

        elapsed = time.perf_counter() - start
        return LoadStats(len(nodes), len(edges), elapsed)

    def _rows(self, result):
        """Kuzu's QueryResult isn't directly iterable — pull rows via has_next()/get_next()."""
        out = []
        while result.has_next():
            out.append(result.get_next())
        return out

    def query_1hop(self, start_id):
        result = self._conn.execute(
            "MATCH (a:User {id: $id})-[:FRIEND]->(b:User) RETURN b.id AS id LIMIT 100",
            {"id": start_id},
        )
        return [row[0] for row in self._rows(result)]

    def query_2hop(self, start_id):
        result = self._conn.execute(
            "MATCH (a:User {id: $id})-[:FRIEND*2..2]->(b:User) RETURN DISTINCT b.id AS id LIMIT 100",
            {"id": start_id},
        )
        return [row[0] for row in self._rows(result)]

    def query_3hop(self, start_id):
        result = self._conn.execute(
            "MATCH (a:User {id: $id})-[:FRIEND*3..3]->(b:User) RETURN DISTINCT b.id AS id LIMIT 100",
            {"id": start_id},
        )
        return [row[0] for row in self._rows(result)]

    def point_lookup(self, node_id):
        result = self._conn.execute(
            "MATCH (a:User {id: $id}) RETURN a.id AS id, a.country AS country", {"id": node_id}
        )
        if result.has_next():
            row = result.get_next()
            return {"id": row[0], "country": row[1]}
        return {}

    def filtered_lookup(self, country, limit=100):
        result = self._conn.execute(
            f"MATCH (a:User {{country: $country}}) RETURN a.id AS id LIMIT {int(limit)}",
            {"country": country},
        )
        return [row[0] for row in self._rows(result)]

    def aggregation(self):
        result = self._conn.execute(
            "MATCH (a:User) RETURN a.country AS country, count(*) AS cnt ORDER BY cnt DESC"
        )
        return [{"country": row[0], "cnt": row[1]} for row in self._rows(result)]

    def write_touch(self, node_id):
        self._conn.execute(
            "MATCH (a:User {id: $id}) SET a.visits = a.visits + 1", {"id": node_id}
        )

    def footprint(self):
        size_bytes = sum(
            os.path.getsize(os.path.join(dp, f))
            for dp, _, filenames in os.walk(self._db_path)
            for f in filenames
        )
        return {"available": True, "on_disk_size_mb": round(size_bytes / (1024 * 1024), 2)}