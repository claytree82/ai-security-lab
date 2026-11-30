import datetime
import pathlib
import subprocess
import sys
import traceback
import mailer

LOG_FILE = pathlib.Path("daily_run.log")


def log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def main() -> None:
    use_cached = "--cached" in sys.argv
    today = datetime.date.today().isoformat()
    md_path = pathlib.Path("digests") / f"{today}-ai-sec-daily.md"

    try:
        cmd = [sys.executable, "newspaper.py"]
        if use_cached:
            cmd.append("--cached")

        log(f"Starting daily intel run: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)

        if not md_path.exists():
            raise FileNotFoundError(f"Expected digest not found: {md_path}")

        log(f"Sending digest {md_path} via Gmail SMTP...")
        mailer.send_digest(md_path)
        log("SUCCESS: Daily AI Security Dispatch generated and emailed.")
    except Exception:
        log("ERROR during daily run:\n" + traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
