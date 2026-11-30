"""Shared logical processes (LPs) and the contract every server model must follow.

        ClientLP  --REQUEST-->  ServerLP (the mechanism being studied)  --RESPONSE-->  CollectorLP

* ClientLP     replays the request list: one ARRIVAL event per request, each one
               schedules the next (the "arrival event" of the course's reference design).
* ServerLP     YOU write this, one subclass per mechanism (see AsyncServerLP below).
* CollectorLP  receives RESPONSE, stamps the finishing time.

How time passes (important!): nothing sleeps. To say "this takes 5 ms", an LP
schedules an event for itself 5 ms in the future; the framework's dispatcher then
jumps the simulated clock to that moment. `start_cpu` and `start_io` do exactly that.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List

from bkitevsim.core import BkSysLogicalProcess, Event #framework gốc của thầy

from .config import SimConfig
from .metrics import TimeWeighted
from .workload import DONE, PENDING, REJECTED, Request #lấy các trạng thái req và reg

# id cố định cho 3 logical process
# ClientLP: đọc danh sách Request từ workload.py, gửi từng request đến server đúng giờ t_arrival.
# ServerLP: khung chung của cả 3 cơ chế, nội dung sẽ do 3 cơ chế định nghĩa
# CollectorLP: nhận câu trả lời và ghi t_done.
CLIENT_ID, SERVER_ID, COLLECTOR_ID = 1, 2, 3

# 5 loại event sử dụng bởi 3 cơ chế
EV_ARRIVAL = "ARRIVAL"     # client -> client : request thứ i sắp tới
EV_REQUEST = "REQUEST"     # client -> server : chính request đó
EV_CPU_DONE = "CPU_DONE"   # server -> server : một lượt CPU vừa xong
EV_IO_DONE = "IO_DONE"     # server -> server : database đã trả lời (= completion notification)
EV_RESPONSE = "RESPONSE"   # server -> collector : câu trả lời (hoặc lời từ chối)

#class ClientLP kế thừa từ framework gốc của thầy, 2 class còn lại cũng kế thừa tương tự
class ClientLP(BkSysLogicalProcess):
    """Plays the clients: sends each request to the server at its arrival time."""

    def __init__(self, lp_id: int, requests: List[Request], server_id: int = SERVER_ID):
        super().__init__(lp_id)  #gọi hàm khởi tạo của lớp cha trước
        self.requests = requests # danh sách request từ generate_requests
        self.server_id = server_id # gửi tới ai

    def initialize(self) -> None: # framework gọi 1 lần trước khi chạy
        if self.requests:       #danh sách không rỗng thì hẹn req số 0 đến 
            self._schedule_arrival(0)

    def _schedule_arrival(self, i: int) -> None:
        self.send_event(Event(timestamp=self.requests[i].t_arrival, sender_id=self.lp_id, #timestamp tuyệt đối
                              receiver_id=self.lp_id, event_type=EV_ARRIVAL, payload=i))#tự gửi cho mình kèm số thứ tự i

    def handle_event(self, event: Event) -> None:
        if event.event_type != EV_ARRIVAL:              # nhận sai loại thì báo lỗi
            raise ValueError(f"ClientLP got unexpected event {event.event_type}")
        i = event.payload
        #gửi req tới server cùng giờ với sự kiện đang xử lý (đến là gửi ngay)
        self.send_event(Event(timestamp=event.timestamp, sender_id=self.lp_id,
                              receiver_id=self.server_id, event_type=EV_REQUEST,
                              payload=self.requests[i]))                        
        if i + 1 < len(self.requests): # hẹn request kế tiếp 
            self._schedule_arrival(i + 1)


class CollectorLP(BkSysLogicalProcess):
    """Receives every answer and stamps the time it arrived."""

    def __init__(self, lp_id: int):
        super().__init__(lp_id)
        self.received = 0

    def initialize(self) -> None:
        pass

    def handle_event(self, event: Event) -> None:
        if event.event_type != EV_RESPONSE: # nhận sai loại thì báo lỗi
            raise ValueError(f"CollectorLP got unexpected event {event.event_type}")
        req: Request = event.payload # lấy request ra khỏi sự kiện
        req.t_done = event.timestamp # đóng dấu giờ xong
        #request bị từ chối cũng đi qua đây và được đóng dấu t_done, nhưng 
        #summarize chỉ tính DONE vào thời gian đáp ứng
        self.received += 1

#3 cơ chế chỉ được dùng các hàm trong này
class AsyncServerLP(BkSysLogicalProcess, ABC):
    """Base class of every mechanism (event loop / kernel threads / virtual threads).

    A model only decides WHO may use the CPU and WHETHER a request keeps its slot
    while it waits for the database. It does that by implementing three hooks:

        on_request(req)   a new request arrived
        on_cpu_done(req)  the CPU burst of `req` finished
        on_io_done(req)   the database answered `req`  -> normally call self.respond(req)

    and by using these helpers (all time bookkeeping is done for you):

        self.now                      current simulated time
        self.start_cpu(req, extra=0)  req starts using a CPU now; CPU_DONE comes after cpu_time + extra
        self.start_io(req)            req waits for the database; IO_DONE comes after io_time
        self.respond(req)             answer the request
        self.reject(req)              refuse the request (e.g. queue full)
        self.schedule_self(delay, event_type, payload)   your own events (override on_other_event)
        self.set_cpu_busy(n)          MUST be called whenever the number of busy CPUs changes
        self.set_waiting(n)           MUST be called whenever the number of requests waiting
                                      for a CPU / thread / slot changes
    """

    NAME = "abstract" #mỗi mô hình đổi thành tên riêng ->debug

    def __init__(self, lp_id: int, cfg: SimConfig, collector_id: int = COLLECTOR_ID):
        super().__init__(lp_id)
        self.cfg = cfg                      #lưu cfg và collector_id
        self.collector_id = collector_id
        self.cpu_slots = cfg.cores   # số CPU tối đa mô hình dùng được, event loop hạ xuống 1
        self._n_in_system = 0           #bộ đếm "đang có bao nhiêu request trong hệ thống"
        w = (cfg.warmup, cfg.duration)  #hai đầu cửa sổ đo
        # tạo 3 máy tính trung bình theo thời gian: cpu_busy (số CPU đang bận),
        # waiting (số request đang chờ), in_system (số request đang ở trong hệ thống)
        self.cpu_busy = TimeWeighted(*w)
        self.waiting = TimeWeighted(*w)
        self.in_system = TimeWeighted(*w)

    # ---- hooks the model implements ---------------------------------------
    @abstractmethod         #do mỗi cơ chế tự implement các hàm này
    def on_request(self, req: Request) -> None: ...

    @abstractmethod
    def on_cpu_done(self, req: Request) -> None: ...

    @abstractmethod
    def on_io_done(self, req: Request) -> None: ...

    def on_other_event(self, event: Event) -> None: # mặc định báo lỗi event lạ, cơ chế nào có event riêng thì ghi đè
        raise ValueError(f"{self.NAME}: unexpected event {event.event_type}")

    # ---- helpers for models -----------------------------------------------
    @property
    def now(self) -> float: #trả về local_virt_time (giờ của sự kiện hiện tại)
        return self.local_virt_time
    # hẹn event cho chính server sau delay
    def schedule_self(self, delay: float, event_type: str, payload: Any = None) -> None:
        self._send(delay, self.lp_id, event_type, payload)

    def start_cpu(self, req: Request, extra: float = 0.0) -> None:
        if req.t_cpu_start is None: # chỉ ghi lần đầu
            req.t_cpu_start = self.now #giờ bắt đầu dùng CPU -> để tính wait_time
        self.schedule_self(req.cpu_time + extra, EV_CPU_DONE, req) #hẹn CPU_DONE
        # extra là phụ phí: kernel truyền ctx_switch_cost, virtual truyền park_cost,
        # event loop để 0. wait_time = t_cpu_start − t_arrival.

    def start_io(self, req: Request) -> None: #hẹn IO_DONE sau io_time (k có phụ phí)
        self.schedule_self(req.io_time, EV_IO_DONE, req)

    def respond(self, req: Request) -> None: #đều gọi finish, chỉ khác trạng thái ghi lại
        self._finish(req, DONE)

    def reject(self, req: Request) -> None:
        self._finish(req, REJECTED)

    def set_cpu_busy(self, n: int) -> None:
        if not 0 <= n <= self.cpu_slots: #số cpu bận mà âm hoặc vượt số có thật thì báo lỗi
            raise ValueError(f"{self.NAME}: busy CPUs = {n}, but only {self.cpu_slots} exist")
        self.cpu_busy.update(self.now, n) #đưa số liệu vào TimeWeighted (cộng area của giá trị cũ rồi nhận giá trị mới)
    #tương tự cho số request đang chờ
    def set_waiting(self, n: int) -> None:
        if n < 0:
            raise ValueError(f"{self.NAME}: negative waiting count")
        self.waiting.update(self.now, n)

    # ---- internals ---------------------------------------------------------
    #nơi duy nhất tạo sự kiện của server
    def _send(self, delay: float, receiver: int, event_type: str, payload: Any) -> None:
        if delay < 0:
            raise ValueError(f"{self.NAME}: cannot schedule {event_type} in the past (delay={delay})")
        self.send_event(Event(timestamp=self.now + delay, sender_id=self.lp_id, # giờ = bây giờ + độ trễ
                              receiver_id=receiver, event_type=event_type, payload=payload))

    def _finish(self, req: Request, status: str) -> None:
        if req.status != PENDING: # trả lời 2 lần là lỗi nặng
            raise RuntimeError(f"{self.NAME}: request {req.req_id} answered twice")
        req.status = status     # ghi DONE hoặc REJECTED
        self._n_in_system -= 1  # hệ thống bớt 1 request
        self.in_system.update(self.now, self._n_in_system)
        self._send(0.0, self.collector_id, EV_RESPONSE, req) # gửi collector, độ trễ 0
    #quản lý event 
    def handle_event(self, event: Event) -> None:
        t = event.event_type
        if t == EV_REQUEST: #Với REQUEST, base cập nhật số req trước, rồi mới gọi mô hình
            self._n_in_system += 1
            self.in_system.update(self.now, self._n_in_system)
            self.on_request(event.payload)
        elif t == EV_CPU_DONE:
            self.on_cpu_done(event.payload)
        elif t == EV_IO_DONE:
            self.on_io_done(event.payload)
        else:
            self.on_other_event(event)

    def initialize(self) -> None:
        pass

    def collect_stats(self) -> Dict[str, float]:
        """Time-weighted statistics over the measurement window."""
        return {
            "cpu_utilization": self.cpu_busy.mean() / self.cpu_slots, #số CPU bận trung bình ÷ số CPU có thể dùng, ra tỷ lệ 0 đến 1
            "mean_waiting": self.waiting.mean(), #độ dài hàng đợi
            "max_waiting": self.waiting.max,        
            "mean_in_system": self.in_system.mean(), #tổng số request đang ở trong hệ thống
            "max_in_system": self.in_system.max,
        }
