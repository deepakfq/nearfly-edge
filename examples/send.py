"""Sends a made-up temperature every two seconds. Run `nearfly-edge run` first."""
import random
import time

from nearfly_edge import NearFlyEdge

edge = NearFlyEdge()
while True:
    value = round(21 + random.random(), 1)
    edge.send("temperature", {"value": value, "unit": "C", "test": True})
    print("sent", value)
    time.sleep(2)
