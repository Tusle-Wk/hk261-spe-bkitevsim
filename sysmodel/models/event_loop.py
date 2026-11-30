"""EVENT LOOP model  (represents JavaScript/Node.js, Python asyncio).

Owner: Nguyễn Minh Khôi - 2411708          Reviewer: Nguyễn Phạm Hiếu Hòa - 2411142

Idea in one paragraph
---------------------
ONE thread runs everything. A request runs its CPU burst from start to end: nothing can
interrupt it, so one long burst delays every request behind it (head-of-line blocking).
When the request starts waiting for the database it hands the thread back, so other
requests run meanwhile. Many requests may be waiting for the database at the same time,
there is no limit.

Rules (see docs/DECISIONS.md section 11):
  * cpu_slots = 1, whatever cfg.cores says.
  * FIFO queue for the single CPU.
  * waiting for I/O does NOT hold the CPU and does NOT count as "waiting".
  * no extra cost (no context switch, no park cost).
  * queue_limit: a request that cannot start right now is rejected if `waiting` already
    equals queue_limit.

TODO (in this order; run `python3 -m unittest tests.test_event_loop -v` after each step)
  [x] 1. __init__: set self.cpu_slots = 1, make a deque for waiting requests, a "busy" flag.
  [x] 2. on_request: apply the queue_limit rule (self.reject), else queue the request,
         call self.set_waiting(len(queue)) and try to dispatch.
  [x] 3. _dispatch: if idle and the queue is not empty -> pop the oldest request,
         self.set_cpu_busy(1), self.set_waiting(len(queue)), self.start_cpu(req).
  [x] 4. on_cpu_done: self.set_cpu_busy(0), self.start_io(req), then dispatch the next one.
  [x] 5. on_io_done: self.respond(req).
  [x] 6. Write your paragraph for the report (what this model represents, what it ignores)
         (see docs/report_parts/A_event_loop.docx).

Hint: this is almost the same as sysmodel/models/reference.py. The difference is that
YOU must be able to explain every line (the lecturer will ask). Do not paste from the
reference without understanding it.
"""
from __future__ import annotations

from collections import deque
from typing import Any

from ..base import AsyncServerLP
from ..config import SimConfig
from ..workload import Request


class EventLoopServer(AsyncServerLP):
    NAME = "event_loop"

    def __init__(self, lp_id: int, cfg: SimConfig, **kw: Any) -> None:
        super().__init__(lp_id, cfg, **kw)
        # Step 1: Ép dùng 1 luồng CPU duy nhất bất kể cfg.cores, tạo hàng đợi FIFO và cờ bận
        self.cpu_slots: int = 1
        self._queue: deque[Request] = deque()
        self._busy: bool = False

    def on_request(self, req: Request) -> None:
        # Step 2: Từ chối nếu CPU đang bận (không thể chạy ngay) và hàng đợi chờ đã chạm queue_limit
        limit = self.cfg.queue_limit
        if limit is not None and self._busy and len(self._queue) >= limit: 
            self.reject(req)
            return

        self._queue.append(req)
        self.set_waiting(len(self._queue))
        self._dispatch()

    def _dispatch(self) -> None:
        # Step 3: Nếu CPU rảnh và hàng đợi có request -> lấy request đầu tiên đưa vào CPU
        if self._busy or not self._queue:
            return

        req = self._queue.popleft()
        self._busy = True
        self.set_cpu_busy(1)
        self.set_waiting(len(self._queue))
        self.start_cpu(req)

    def on_cpu_done(self, req: Request) -> None:
        # Step 4: Nhả CPU ngay khi xong CPU burst, đẩy I/O chạy nền không chặn và gọi request kế tiếp
        self._busy = False
        self.set_cpu_busy(0)
        self.start_io(req)
        self._dispatch()

    def on_io_done(self, req: Request) -> None:
        # Step 5: Hoàn tất vòng đời request và gửi phản hồi về CollectorLP
        self.respond(req)