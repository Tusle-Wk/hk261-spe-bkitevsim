"""Tests for LadderQueue ordering.

Run from the framework root:
    python3 -m unittest tests.test_ladder_queue -v

The queue is compared against a plain heapq model: whatever order the heap
returns is, by definition, the correct order (smallest timestamp first,
insertion order for equal timestamps).
"""
import heapq
import random
import unittest

# Import bkitevsim.core first: importing bkitevsim.queues directly hits a
# circular import in the framework.
from bkitevsim.core import Event, Simulation, SimulationOptions, BkSysLogicalProcess
from bkitevsim.queues.ladder_queue import LadderQueue


def make_event(ts, tag=None):
    return Event(timestamp=ts, sender_id=0, receiver_id=0, event_type="X", payload=tag)


class HeapModel:
    """Reference priority queue: (timestamp, insertion order)."""

    def __init__(self):
        self._h = []
        self._n = 0

    def push(self, ev):
        heapq.heappush(self._h, (ev.timestamp, self._n, ev))
        self._n += 1

    def pop(self):
        return heapq.heappop(self._h)[2] if self._h else None

    def __len__(self):
        return len(self._h)


class LadderQueueOrderTest(unittest.TestCase):
    def test_far_future_event_does_not_jump_ahead(self):
        # The case reported on the forum: bucket index wrapped around (1030 -> 6).
        q = LadderQueue(bucket_width=1.0, num_buckets=1024)
        q.push(make_event(1030.0))
        q.push(make_event(10.0))
        self.assertEqual([q.pop().timestamp, q.pop().timestamp], [10.0, 1030.0])

    def test_small_bucket_width_long_horizon(self):
        # bucket_width=0.001 (as in coroutine_network_sim) wraps after ~1.024 time units.
        q = LadderQueue(bucket_width=0.001, num_buckets=1024)
        q.push(make_event(2.5))
        q.push(make_event(0.1))
        q.push(make_event(1.5))
        self.assertEqual([q.pop().timestamp for _ in range(3)], [0.1, 1.5, 2.5])

    def test_equal_timestamps_are_fifo(self):
        q = LadderQueue(bucket_width=1.0)
        for tag in "abcd":
            q.push(make_event(5.0, tag))
        self.assertEqual([q.pop().payload for _ in range(4)], list("abcd"))

    def test_random_push_then_pop_matches_heap(self):
        rng = random.Random(1)
        for bw in (0.001, 0.1, 1.0, 7.3):
            q, ref = LadderQueue(bucket_width=bw), HeapModel()
            for i in range(2000):
                ev = make_event(round(rng.uniform(0, 5000), 3), i)
                q.push(ev)
                ref.push(ev)
            while len(ref):
                self.assertIs(q.pop(), ref.pop(), f"bucket_width={bw}")
            self.assertTrue(q.is_empty())
            self.assertIsNone(q.pop())

    def test_interleaved_push_pop_matches_heap(self):
        # A simulation pushes new events (later than "now") between pops.
        rng = random.Random(2)
        for bw in (0.001, 0.5, 1.0):
            q, ref = LadderQueue(bucket_width=bw), HeapModel()
            now = 0.0
            for _ in range(300):
                ev = make_event(round(rng.uniform(0, 3), 3))
                q.push(ev)
                ref.push(ev)
            for step in range(3000):
                if rng.random() < 0.5 and len(ref):
                    a, b = q.pop(), ref.pop()
                    self.assertIs(a, b, f"bucket_width={bw}, step={step}")
                    now = a.timestamp
                else:
                    ev = make_event(round(now + rng.uniform(0, 2000), 3))
                    q.push(ev)
                    ref.push(ev)
            while len(ref):
                self.assertIs(q.pop(), ref.pop())

    def test_peek_agrees_with_pop(self):
        rng = random.Random(3)
        q = LadderQueue(bucket_width=0.01)
        for _ in range(500):
            q.push(make_event(round(rng.uniform(0, 100), 4)))
        while q:
            ts = q.peek_timestamp()
            self.assertIs(q.peek(), q.peek())
            self.assertEqual(q.pop().timestamp, ts)

    def test_pop_events_after(self):
        rng = random.Random(4)
        q = LadderQueue(bucket_width=0.5)
        times = [round(rng.uniform(0, 3000), 2) for _ in range(800)]
        for t in times:
            q.push(make_event(t))
        cut = 1500.0
        removed = q.pop_events_after(cut)
        self.assertEqual(sorted(e.timestamp for e in removed), sorted(t for t in times if t > cut))
        self.assertEqual(len(q), sum(1 for t in times if t <= cut))
        self.assertEqual([q.pop().timestamp for _ in range(len(q))], sorted(t for t in times if t <= cut))


class _RecorderLP(BkSysLogicalProcess):
    """Sends itself events at out-of-order creation times and records handling order."""

    def __init__(self, lp_id, times=(), **kw):
        super().__init__(lp_id, **kw)
        self.times = times
        self.seen = []

    def initialize(self):
        for t in self.times:
            self.send_event(Event(timestamp=t, sender_id=self.lp_id,
                                  receiver_id=self.lp_id, event_type="PING"))

    def handle_event(self, event):
        self.local_virt_time = event.timestamp
        self.seen.append(event.timestamp)


class EndToEndOrderTest(unittest.TestCase):
    def test_dispatcher_handles_events_in_time_order(self):
        # bucket_width=0.001 + end_time=5.0 reaches far beyond 1.024 time units.
        opts = SimulationOptions(end_time=5.0, dispatcher="sequential", bucket_width=0.001)
        sim = Simulation(opts, models={"rec": _RecorderLP})
        lp = sim.create_lp(0, "rec", times=(3.0, 0.5, 2.0, 1.5, 0.2))
        sim.run()
        self.assertEqual(lp.seen, sorted(lp.seen))
        self.assertEqual(len(lp.seen), 5)


if __name__ == "__main__":
    unittest.main()
