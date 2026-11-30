"""ReferenceServer: the simplest possible server. COPY THIS FILE to start a new model.

Rules of this server:
  * ONE CPU, requests wait in a FIFO queue for it.
  * While a request waits for the database it does NOT hold the CPU (non-blocking I/O).
  * queue_limit (if set) = how many requests may wait; more than that are rejected.

With io_mean = 0 this is exactly an M/M/1 queue (M/M/1/K with queue_limit), so its
results can be checked against textbook formulas -- tests/test_core.py does that.
"""
from __future__ import annotations

from collections import deque

from ..base import AsyncServerLP
from ..workload import Request

#mô hình đơn giản nhất: 1 CPU, hàng đợi FIFO, chờ I/O thì không giữ CPU (giống event loop)
class ReferenceServer(AsyncServerLP):
    NAME = "reference"

    def __init__(self, lp_id, cfg, **kw):
        super().__init__(lp_id, cfg, **kw) #gọi lớp cha
        self.cpu_slots = 1            # ghi đè số core =1
        self._queue = deque()         # hàng đợi hai đầu, lấy phần tử đầu rất nhanh
        self._busy = False              #cpu có đang bận ko

    def on_request(self, req: Request) -> None:
        limit = self.cfg.queue_limit
        #có queue limit và cpu bận và hàng đợi đầy -> reject
        if limit is not None and self._busy and len(self._queue) >= limit:
            self.reject(req)
            return
        #ngược lại thì xếp vào hàng, set_waiting rồi dispatch
        self._queue.append(req)
        self.set_waiting(len(self._queue))
        self._dispatch()

    def _dispatch(self) -> None:
        if self._busy or not self._queue: #CPU bận hoặc hàng rỗng thì thôi
            return
        # không thì lấy request đầu hàng, đặt bận, 
        # báo set_cpu_busy(1) và set_waiting, rồi start_cpu
        req = self._queue.popleft()
        self._busy = True
        self.set_cpu_busy(1)
        self.set_waiting(len(self._queue))
        self.start_cpu(req)

    def on_cpu_done(self, req: Request) -> None:
        # CPU rảnh, báo set_cpu_busy(0), start_io (sang database mà không giữ CPU)
        # rồi _dispatch() để request kế tiếp lên CPU ngay
        self._busy = False
        self.set_cpu_busy(0)
        self.start_io(req)            # wait for the database WITHOUT holding the CPU
        self._dispatch()              # next request may use the CPU right now

    def on_io_done(self, req: Request) -> None:
        self.respond(req) #xong rồi thì respond, kết thúc
