"""MULTI KERNEL THREAD model  (represents Bun, Python 3.13 without the GIL, classic thread pools).

Owner: Trần Thiện Huy - 2311254            Reviewer: Nguyễn Minh Khôi - 2411708

Idea in one paragraph
---------------------
Every request gets its OWN operating-system thread, but threads are expensive, so there
are at most cfg.thread_limit of them. A thread keeps living while its request waits for
the database ("blocking I/O"): it just sleeps, but nobody else can use that thread and it
still counts against the limit. Threads share cfg.cores CPU cores, so at most `cores`
threads compute at the same time. Taking a core costs a little extra (context switch).

Two different queues exist, do not mix them up:
  q_thread : requests that have not got a thread yet (thread_limit reached)
  q_core   : requests that HAVE a thread but wait for a free core

Rules (see docs/DECISIONS.md section 11):
  * cpu_slots = cfg.cores.
  * a request needs a free thread first, then a free core.
  * the thread is released only AFTER the I/O is finished (in on_io_done), NOT in on_cpu_done.
  * the core is released when the CPU burst ends (on_cpu_done), the I/O does not use a core.
  * each CPU burst costs `cfg.ctx_switch_cost` extra: self.start_cpu(req, extra=cfg.ctx_switch_cost).
  * waiting = len(q_thread) + len(q_core)  (requests that arrived but have not started CPU).
  * queue_limit: if the request cannot start CPU immediately (no free thread or no free core)
    and waiting already equals queue_limit -> self.reject(req).

Implemented
  [x] 1. __init__: cpu_slots = cfg.cores; free_threads = cfg.thread_limit; free_cores = cfg.cores;
         two deques q_thread and q_core.
  [x] 2. helper _update_waiting(): self.set_waiting(len(q_thread) + len(q_core)).
  [x] 3. on_request: reject rule; else if a thread is free take it, else append to q_thread.
         Then try to give cores (helper _dispatch_cores).
  [x] 4. _dispatch_cores: while a core is free and q_core is not empty: pop, free_cores -= 1,
         self.set_cpu_busy(cores - free_cores), update waiting, start_cpu with the switch cost.
  [x] 5. on_cpu_done: free the core (set_cpu_busy again), self.start_io(req), dispatch cores.
         The thread is NOT released here.
  [x] 6. on_io_done: release the thread; if q_thread is not empty the oldest request takes it
         and moves to q_core; dispatch cores; then self.respond(req).
  [x] 7. Tests confirm thread_limit=1 serves one request at a time, including during I/O.
  [x] 8. Report explanation: docs/report_parts/B_kernel_thread.docx.

The on_io_done order is documented in the implementation and report: the oldest waiting
request receives the released thread before newer arrivals can take it.
"""

from __future__ import annotations

from collections import deque

from ..base import AsyncServerLP
from ..workload import Request


class KernelThreadServer(AsyncServerLP):
    NAME = "kernel_threads"

    def __init__(self, lp_id, cfg, **kw):
        super().__init__(lp_id, cfg, **kw)
        self.cpu_slots = cfg.cores
        self._free_threads = cfg.thread_limit
        self._free_cores = cfg.cores
        self._q_thread = deque()  # chưa có thread
        self._q_core = deque()  # có thread, chờ lõi

    def _update_waiting(self) -> None:
        self.set_waiting(len(self._q_thread) + len(self._q_core))

    def _dispatch_cores(self) -> None:
        # còn lõi trống thì cho request đầu hàng q_core chạy
        while self._free_cores > 0 and self._q_core:
            req = self._q_core.popleft()
            self._free_cores -= 1
            self.set_cpu_busy(self.cpu_slots - self._free_cores)
            self._update_waiting()
            self.start_cpu(req, extra=self.cfg.ctx_switch_cost)

    def on_request(self, req: Request) -> None:
        limit = self.cfg.queue_limit
        # còn lõi trống thì q_core luôn rỗng => có thread và có lõi là chạy được
        can_start_now = self._free_threads > 0 and self._free_cores > 0
        if (
            limit is not None
            and not can_start_now
            and len(self._q_thread) + len(self._q_core) >= limit
        ):
            self.reject(req)
            return
        if self._free_threads > 0:
            self._free_threads -= 1
            self._q_core.append(req)
        else:
            self._q_thread.append(req)
        self._dispatch_cores()
        # cập nhật sau dispatch để request chạy ngay => không bị tính là đang chờ
        self._update_waiting()

    def on_cpu_done(self, req: Request) -> None:
        # chỉ nhả lõi, thread vẫn giữ trong lúc chờ I/O
        self._free_cores += 1
        self.set_cpu_busy(self.cpu_slots - self._free_cores)
        self.start_io(req)
        self._dispatch_cores()

    def on_io_done(self, req: Request) -> None:
        # Thứ tự: trao thread -> cấp lõi -> trả lời.
        # Thread được trao thẳng cho request chờ lâu nhất, không cộng vào _free_threads,
        # => request đến sau không chen lên được.
        if self._q_thread:
            self._q_core.append(self._q_thread.popleft())
        else:
            self._free_threads += 1
        self._dispatch_cores()
        self._update_waiting()
        self.respond(req)
