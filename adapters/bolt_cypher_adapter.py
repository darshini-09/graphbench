"""
Works for CognoDB and Neo4j AuraDB Free unchanged — both speak openCypher
over Bolt, so one adapter class covers both; only the connection details
differ (passed in via __init__).
"""
import time
from neo4j import GraphDatabase, basic_auth
from adapters.base import GraphAdapter, LoadStats


class BoltCypherAdapter(GraphAdapter):
    def __init__(self, name, uri, user, password):
        self.name = name
        self._uri = uri
        self._user = user
        self._password = password
        self._driver = None

    def connect(self):
        self._driver = GraphDatabase.driver(self._uri, auth=basic_auth(self._user, self._password))
        self._driver.verify_connectivity()

    def close(self):
        if self._driver:
            self._driver.close()

    def clear(self):
        with self._driver.session() as s:
            s.run("MATCH (n) DETACH DELETE n").consume()

    def load_graph(self, nodes, edges, batch_size=2000):
        start = time.perf_counter()
        with self._driver.session() as s:
            s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE").consume()
            s.run("CREATE INDEX IF NOT EXISTS FOR (u:User) ON (u.country)").consume()

            for i in range(0, len(nodes), batch_size):
                batch = [{"id": n[0], "country": n[1]} for n in nodes[i:i + batch_size]]
                s.run(
                    "UNWIND $rows AS row MERGE (u:User {id: row.id}) SET u.country = row.country, u.visits = 0",
                    parameters={"rows": batch},
                ).consume()

            for i in range(0, len(edges), batch_size):
                batch = [{"src": e[0], "dst": e[1]} for e in edges[i:i + batch_size]]
                s.run(
                    """UNWIND $rows AS row
                       MATCH (a:User {id: row.src}), (b:User {id: row.dst})
                       MERGE (a)-[:FRIEND]->(b)""",
                    parameters={"rows": batch},
                ).consume()

        elapsed = time.perf_counter() - start
        return LoadStats(len(nodes), len(edges), elapsed)

    def query_1hop(self, start_id):
        with self._driver.session() as s:
            result = s.run(
                "MATCH (a:User {id: $id})-[:FRIEND]->(b:User) RETURN b.id AS id LIMIT 100",
                parameters={"id": start_id},
            )
            return [r["id"] for r in result]

    def query_2hop(self, start_id):
        with self._driver.session() as s:
            result = s.run(
                "MATCH (a:User {id: $id})-[:FRIEND*2..2]->(b:User) RETURN DISTINCT b.id AS id LIMIT 100",
                parameters={"id": start_id},
            )
            return [r["id"] for r in result]

    def query_3hop(self, start_id):
        with self._driver.session() as s:
            result = s.run(
                "MATCH (a:User {id: $id})-[:FRIEND*3..3]->(b:User) RETURN DISTINCT b.id AS id LIMIT 100",
                parameters={"id": start_id},
            )
            return [r["id"] for r in result]

    def point_lookup(self, node_id):
        with self._driver.session() as s:
            result = s.run("MATCH (a:User {id: $id}) RETURN a.id AS id, a.country AS country",
                            parameters={"id": node_id}).single()
            return dict(result) if result else {}

    def filtered_lookup(self, country, limit=100):
        with self._driver.session() as s:
            result = s.run(
                "MATCH (a:User {country: $country}) RETURN a.id AS id LIMIT $limit",
                parameters={"country": country, "limit": limit},
            )
            return [r["id"] for r in result]

    def aggregation(self):
        with self._driver.session() as s:
            result = s.run(
                "MATCH (a:User) RETURN a.country AS country, count(*) AS cnt ORDER BY cnt DESC"
            )
            return [dict(r) for r in result]

    def write_touch(self, node_id):
        with self._driver.session() as s:
            s.run("MATCH (a:User {id: $id}) SET a.visits = coalesce(a.visits, 0) + 1",
                  parameters={"id": node_id}).consume()

    def footprint(self):
        try:
            with self._driver.session() as s:
                result = s.run("CALL dbms.components() YIELD name, versions RETURN name, versions").data()
                return {"available": True, "components": result}
        except Exception:
            return {"available": False, "note": "Store size / memory not exposed via this driver call on this platform."}
