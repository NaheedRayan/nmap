#!/usr/bin/env python3
"""
Demo server: cycles ports open/close so nmap-watch can detect changes.
Run this in a second terminal while nmap-watch is running.
"""
import socket
import time
import threading
import sys

PORTS = [8080, 8888, 8443]  # in nmap top-100, visible with --scan-type quick
CYCLE_SECONDS = 15  # how long each port stays open


def serve(port: int, stop_event: threading.Event) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.listen(1)
        s.settimeout(1)
        print(f"  [+] port {port} OPEN")
        while not stop_event.is_set():
            try:
                conn, _ = s.accept()
                conn.close()
            except socket.timeout:
                continue
    print(f"  [-] port {port} CLOSED")


def main() -> None:
    print(f"Demo server — cycles ports {PORTS} open/close every {CYCLE_SECONDS}s")
    print("Run nmap-watch alongside:  python3 main.py 127.0.0.1 --interval 8s --scan-type quick")
    print("Ctrl+C to stop.\n")

    stops: dict[int, threading.Event] = {}
    threads: dict[int, threading.Thread] = {}

    step = 0
    try:
        while True:
            port = PORTS[step % len(PORTS)]

            # open this port
            ev = threading.Event()
            t = threading.Thread(target=serve, args=(port, ev), daemon=True)
            t.start()
            stops[port] = ev
            threads[port] = t

            time.sleep(CYCLE_SECONDS)

            # close oldest open port if more than 2 open
            if len(stops) > 2:
                oldest = PORTS[(step - 1) % len(PORTS)]
                if oldest in stops:
                    stops[oldest].set()
                    threads[oldest].join(timeout=3)
                    del stops[oldest]
                    del threads[oldest]

            step += 1

    except KeyboardInterrupt:
        print("\nShutting down...")
        for ev in stops.values():
            ev.set()


if __name__ == "__main__":
    main()
