"""
ArangoDB speaks AQL, not Cypher — every query here is written from scratch
in AQL rather than translated line-by-line from Cypher, since a literal
translation would misrepresent how you'd actually use this platform.
"""
import time
from arango import ArangoClient
from adapters.base import GraphAdapter, LoadStats


class ArangoDBAdapter(GraphAdapter):
    def __init__(self, url, user, password, database):
        self.name = "ArangoDB Oasis"
        self._url = url
        self._user = user
        self._password = password
        self._database_name = database
        self._client = None
        self._db = None

    def connect(self):
        self._client = ArangoClient(hosts=self._url)
        sys_db = self._client.db("_system", username=self._user, password=self._password)
        if not sys_db.has_database(self._database_name):
            sys_db.create_database(self._database_name)
        self._db = self._client.db(self._database_name, username=self._user, password=self._password)

        if not self._db.has_collection("users"):
            self._db.create_collection("users")
        if not self._db.has_collection("friend"):
            self._db.create_collection("friend", edge=True)
        if not self._db.has_graph("social"):
            self._db.create_graph("social", edge_definitions=[{
                "edge_collection": "friend",
                "from_vertex_collections": ["users"],
                "to_vertex_collections": ["users"],
            }])

        users = self._db.collection("users")
        if not any(idx["fields"] == ["country"] for idx in users.indexes()):
            users.add_persistent_index(fields=["country"])

    def close(self):
        pass  # python-arango doesn't hold a persistent connection to explicitly close

    def clear(self):
        self._db.collection("friend").truncate()
        self._db.collection("users").truncate()

    def load_graph(self, nodes, edges, batch_size=2000):
        start = time.perf_counter()
        users = self._db.collection("users")
        friend = self._db.collection("friend")

        for i in range(0, len(nodes), batch_size):
            docs = [{"_key": str(n[0]), "id": n[0], "country": n[1], "visits": 0} for n in nodes[i:i + batch_size]]
            users.insert_many(docs, overwrite=True)

        for i in range(0, len(edges), batch_size):
            docs = [{"_from": f"users/{e[0]}", "_to": f"users/{e[1]}"} for e in edges[i:i + batch_size]]
            friend.insert_many(docs, overwrite=True)

        elapsed = time.perf_counter() - start
        return LoadStats(len(nodes), len(edges), elapsed)

    def query_1hop(self, start_id):
        cursor = self._db.aql.execute(
            "FOR v IN 1..1 OUTBOUND @start friend LIMIT 100 RETURN v.id",
            bind_vars={"start": f"users/{start_id}"},
        )
        return list(cursor)

    def query_2hop(self, start_id):
        cursor = self._db.aql.execute(
            "FOR v IN 2..2 OUTBOUND @start friend LIMIT 100 RETURN DISTINCT v.id",
            bind_vars={"start": f"users/{start_id}"},
        )
        return list(cursor)

    def query_3hop(self, start_id):
        cursor = self._db.aql.execute(
            "FOR v IN 3..3 OUTBOUND @start friend LIMIT 100 RETURN DISTINCT v.id",
            bind_vars={"start": f"users/{start_id}"},
        )
        return list(cursor)

    def point_lookup(self, node_id):
        doc = self._db.collection("users").get(str(node_id))
        return {"id": doc["id"], "country": doc["country"]} if doc else {}

    def filtered_lookup(self, country, limit=100):
        cursor = self._db.aql.execute(
            "FOR u IN users FILTER u.country == @country LIMIT @limit RETURN u.id",
            bind_vars={"country": country, "limit": limit},
        )
        return list(cursor)

    def aggregation(self):
        cursor = self._db.aql.execute(
            "FOR u IN users COLLECT country = u.country WITH COUNT INTO cnt SORT cnt DESC RETURN {country, cnt}"
        )
        return list(cursor)

    def write_touch(self, node_id):
        self._db.aql.execute(
            "LET doc = DOCUMENT('users', @key) UPDATE doc WITH { visits: doc.visits + 1 } IN users",
            bind_vars={"key": str(node_id)},
        )

    def footprint(self):
        try:
            stats = self._db.collection("users").statistics()
            return {"available": True, "collection_stats": stats}
        except Exception:
            return {"available": False, "note": "Collection statistics endpoint not accessible on this tier."}
