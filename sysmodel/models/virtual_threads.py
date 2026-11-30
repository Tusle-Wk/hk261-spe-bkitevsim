"""MULTI VIRTUAL THREAD model  (represents Java 21 Loom / Spring Boot with virtual threads).

Owner: Nguyễn Phạm Hiếu Hòa - 2411142            Reviewer: Trần Thiện Huy - 2311254

Idea in one paragraph
---------------------
Every request gets its own VIRTUAL thread: so cheap that there is no limit. The JVM runs
virtual threads on a few real threads called carriers (one per core). When a virtual thread
waits for the database it is "parked": it gives its carrier back, so the carrier runs another
virtual thread. Programmer's code looks blocking (like kernel threads) but the cost behaves
like an event loop that can use all cores.

Rules (see docs/DECISIONS.md section 11):
  * cpu_slots = cfg.cores (carriers).
  * no limit on the number of requests in the system.
  * the carrier is released when the CPU burst ends, BEFORE the I/O starts.
  * each request pays cfg.park_cost extra once: self.start_cpu(req, extra=cfg.park_cost).
  * waiting = len(queue) = requests waiting for a free carrier.
  * queue_limit: no free carrier and waiting already equals queue_limit -> self.reject(req).

TODO
  [x] 1. __init__: cpu_slots = cfg.cores; free_carriers = cfg.cores; one deque.
  [x] 2. on_request: reject rule, else append to the queue, set_waiting, dispatch.
  [x] 3. _dispatch: while a carrier is free and the queue is not empty: pop, take a carrier,
         set_cpu_busy(cores - free_carriers), set_waiting, start_cpu(req, extra=park_cost).
  [x] 4. on_cpu_done: release the carrier (set_cpu_busy), start_io(req), dispatch.
  [x] 5. on_io_done: respond.
  [x] 6. Check the tests: with cores=1 and park_cost=0 your results must equal the event loop.
  [x] 7. Write your paragraph for the report (see docs/report_parts/C_virtual_thread.txt).

Life of one request in this model:
  arrives -> (waits in self._queue if all carriers are busy) -> mounted on a carrier, computes
  cpu_time + park_cost -> CPU_DONE: unmounts (parks), the carrier goes to the next request
  -> waits io_time for the database without any carrier -> IO_DONE: answered.

Question to be able to answer: how is this different from the event loop with many cores?
(Answer in the report: programming model and cost per task, not the queueing rules. In THIS
simulation the only visible differences are cpu_slots and park_cost. Say that honestly.)
"""
from __future__ import annotations

from collections import deque

from ..base import AsyncServerLP
from ..workload import Request


class VirtualThreadServer(AsyncServerLP):
    NAME = "virtual_threads"
    #gần như event loop nhưng nhiều core, không có bộ đếm thread (thread_limit bị bỏ qua)
    def __init__(self, lp_id, cfg, **kw):
        super().__init__(lp_id, cfg, **kw)
        self.cpu_slots = cfg.cores
        self._free_carriers = cfg.cores
        self._queue = deque()

    def on_request(self, req: Request) -> None:
        # từ chối chỉ khi không còn carrier rảnh và hàng đầy
        limit = self.cfg.queue_limit
        if limit is not None and self._free_carriers == 0 and len(self._queue) >= limit:
            self.reject(req)
            return
        # ngược lại thì xếp hàng, cập nhật waiting, _dispatch luôn nếu carrier đang rảnh
        self._queue.append(req)
        self.set_waiting(len(self._queue))
        self._dispatch()

    def _dispatch(self) -> None:
        # có thể có nhiều carrier rảnh cùng lúc -> dùng while
        while self._free_carriers > 0 and self._queue:
            req = self._queue.popleft()                           # lấy đầu hàng
            self._free_carriers -= 1                              # giảm carrier xuống 1
            self.set_cpu_busy(self.cfg.cores - self._free_carriers)  #cpu bận
            self.set_waiting(len(self._queue))                    # one fewer waiting
            self.start_cpu(req, extra=self.cfg.park_cost)           #hẹn giờ xong cpu = mốc hiện tại +park_cost

    def on_cpu_done(self, req: Request) -> None:
        # req giờ chờ database và nhả carrier trước khi I/O bắt đầu
        self._free_carriers += 1
        self.set_cpu_busy(self.cfg.cores - self._free_carriers) 
        self.start_io(req)
        self._dispatch()

    def on_io_done(self, req: Request) -> None:
        #không có gì để nhả, chỉ respond
        self.respond(req)