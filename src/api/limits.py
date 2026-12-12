import os
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone

DAILY_RUN_CAP = int(os.getenv("DAILY_RUN_CAP", "10"))
IP_HOURLY_RUN_CAP = int(os.getenv("IP_HOURLY_RUN_CAP", "5"))


class LimitReached(Exception):
    pass


class RunLimits:
    def __init__(self, daily=DAILY_RUN_CAP, hourly_per_ip=IP_HOURLY_RUN_CAP):
        self.daily = daily
        self.hourly_per_ip = hourly_per_ip
        self.day = None
        self.used_today = 0
        self.recent = defaultdict(list)
        self.lock = threading.Lock()

    def register(self, ip):
        with self.lock:
            today = datetime.now(timezone.utc).date()
            if today != self.day:
                self.day, self.used_today = today, 0
            now = time.monotonic()
            self.recent[ip] = [stamp for stamp in self.recent[ip] if now - stamp < 3600]
            if self.used_today >= self.daily:
                raise LimitReached("Today’s search limit is used up. It resets at 5:30 am IST.")
            if len(self.recent[ip]) >= self.hourly_per_ip:
                raise LimitReached("Too many searches from your connection. Try again in an hour.")
            self.recent[ip].append(now)
            self.used_today += 1
