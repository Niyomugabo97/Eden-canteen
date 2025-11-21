# orders/firebase.py
"""
Provide `firebase_db` with the following interface used in views:
firebase_db.child("messages").get() -> dict-like or None
firebase_db.child("messages").push(payload)
firebase_db.child("messages").child(key).update({...})
firebase_db.child("messages").child(key).delete()
"""

# Try to set up real firebase if pyrebase or firebase_admin is installed.
# If not, provide a simple in-memory fallback implementation.

try:
    import pyrebase

    # Replace with your actual config if using pyrebase
    config = {
        "apiKey": "<YOUR-API-KEY>",
        "authDomain": "<YOUR-AUTH-DOMAIN>",
        "databaseURL": "<YOUR-DB-URL>",
        "storageBucket": "<YOUR-STORAGE-BUCKET>",
    }
    firebase = pyrebase.initialize_app(config)
    firebase_db = firebase.database()
except Exception:
    # Simple fallback store (server memory). Not persistent across restarts.
    class _FakeRef:
        def __init__(self, store, path=None):
            self._store = store
            self._path = path or []

        def child(self, name):
            return _FakeRef(self._store, self._path + [name])

        def _get_node(self):
            node = self._store
            for p in self._path:
                node = node.setdefault(p, {})
            return node

        def get(self):
            node = self._get_node()
            # return copy to emulate firebase dict of objects
            return dict(node) if node else None

        def push(self, payload):
            node = self._get_node()
            import uuid

            key = uuid.uuid4().hex
            node[key] = payload
            return {"name": key}

        def update(self, payload):
            node = self._get_node()
            if isinstance(node, dict):
                node.update(payload)
            else:
                # replace
                self._store[self._path[-1]] = payload

        def delete(self):
            parent = self._store
            for p in self._path[:-1]:
                parent = parent.get(p, {})
            parent.pop(self._path[-1], None)

    _STORE = {}
    firebase_db = _FakeRef(_STORE)
