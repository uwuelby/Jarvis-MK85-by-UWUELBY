"""CLI: python -m nervous [--once] [--no-clipboard] [--no-tts] [--config PATH] [--verbose]"""
from __future__ import annotations

import argparse
import logging
import sys
import threading

from .bus import NervousBus
from .config import load_config
from .events import Severity
from .notify import ConsoleSink, JsonlSink, TelegramSink, TTSSink
from .sensor import Sensor, SensorRunner
from .sensors.clipboard import ClipboardTracebackSensor
from .sensors.hardware import HardwareSensor
from .sensors.server import ServerTelemetrySensor
from .sensors.wellbeing import FocusSessionSensor, NightOwlSensor


def build_sensors(cfg: dict, no_clipboard: bool) -> list[Sensor]:
    sc = cfg["sensors"]
    out: list[Sensor] = []
    if sc["hardware"].get("enabled"):
        out.append(HardwareSensor(thresholds=sc["hardware"].get("thresholds"),
                                  interval_s=sc["hardware"].get("interval_s", 10)))
    if sc["clipboard"].get("enabled") and not no_clipboard:
        out.append(ClipboardTracebackSensor(interval_s=sc["clipboard"].get("interval_s", 1.5)))
    if sc["night_owl"].get("enabled"):
        out.append(NightOwlSensor(interval_s=sc["night_owl"].get("interval_s", 60)))
    if sc["focus_session"].get("enabled"):
        f = sc["focus_session"]
        out.append(FocusSessionSensor(interval_s=f.get("interval_s", 60),
                                      break_after_min=f.get("break_after_min", 120)))
    if sc["server"].get("enabled") and sc["server"].get("targets"):
        out.append(ServerTelemetrySensor(sc["server"]["targets"],
                                         interval_s=sc["server"].get("interval_s", 30)))
    return out


def build_sinks(cfg: dict, no_tts: bool) -> list:
    sk = cfg["sinks"]
    sinks: list = []
    if sk["console"].get("enabled"):
        sinks.append(ConsoleSink())
    if sk["jsonl"].get("enabled"):
        sinks.append(JsonlSink(sk["jsonl"].get("path") or None))
    if sk["tts"].get("enabled") and not no_tts:
        sinks.append(TTSSink())
    tg = sk["telegram"]
    if tg.get("enabled"):
        sev = Severity[str(tg.get("min_severity", "CRITICAL")).upper()]
        sinks.append(TelegramSink(tg.get("token") or None, tg.get("chat_id") or None, sev))
    return sinks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="nervous", description="Jarvis nervous system")
    ap.add_argument("--once", action="store_true", help="poll all sensors once and exit")
    ap.add_argument("--no-clipboard", action="store_true")
    ap.add_argument("--no-tts", action="store_true")
    ap.add_argument("--config", default=None)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")

    cfg = load_config(args.config)
    bus = NervousBus(cooldown_s=float(cfg.get("cooldown_s", 300)))
    for sink in build_sinks(cfg, args.no_tts):
        bus.subscribe("*", sink)
    runner = SensorRunner(bus, build_sensors(cfg, args.no_clipboard))

    if args.once:
        events = runner.run_once()
        if not events:
            print("Hammasi joyida, Ser. Hodisalar yo'q.")
        return 0

    print("Nervous system ishga tushdi. To'xtatish: Ctrl+C", flush=True)
    runner.start()
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        runner.stop()
        print("To'xtatildi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
