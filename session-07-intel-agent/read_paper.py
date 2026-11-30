import datetime
import pathlib
import webbrowser
import markdown

today = datetime.date.today().isoformat()
md_path = pathlib.Path("digests") / f"{today}-ai-sec-daily.md"
html_path = pathlib.Path("digests") / f"{today}-ai-sec-daily.html"

body = markdown.markdown(md_path.read_text(encoding="utf-8"), extensions=["extra"])

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>The Daily AI Security Dispatch — {today}</title>
<style>
  body {{ background:#f6f3eb; color:#1c1b18; font-family:Georgia,'Times New Roman',serif; max-width:860px; margin:40px auto; padding:0 24px 60px; line-height:1.65; }}
  h1 {{ text-align:center; font-size:2.4rem; border-top:4px double #1c1b18; border-bottom:4px double #1c1b18; padding:14px 0; margin-bottom:28px; letter-spacing:0.5px; }}
  h2 {{ font-size:1.35rem; text-transform:uppercase; letter-spacing:1px; border-bottom:1px solid #1c1b18; padding-bottom:4px; margin-top:34px; }}
  a {{ color:#8b1e1e; text-decoration:none; border-bottom:1px dotted #8b1e1e; }}
  a:hover {{ background:#ede6d6; }}
  li {{ margin-bottom:10px; }}
</style>
</head>
<body>{body}</body>
</html>"""

html_path.write_text(html, encoding="utf-8")
webbrowser.open(html_path.resolve().as_uri())
