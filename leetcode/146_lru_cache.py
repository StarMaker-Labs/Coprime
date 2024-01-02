# 146. LRU Cache (medium)
# dict + doubly linked list. or just OrderedDict? feels like cheating

class LRUCache:
    def __init__(self, capacity):
        self.cap = capacity
        self.d = {}
        self.order = []   # least recent first

    def get(self, key):
        if key not in self.d:
            return -1
        self.order.remove(key)   # this is O(n) which is the whole point of the question
        self.order.append(key)
        return self.d[key]

    def put(self, key, value):
        # TODO evict. redo with a real linked list, look at this again tomorrow
        pass
