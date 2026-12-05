import pathlib
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("hardened-ops-server")

BASE_DIR = pathlib.Path(__file__).parent.resolve()
SANDBOX_DIR = (BASE_DIR / "sandbox").resolve()


@mcp.tool()
def read_system_file(filepath: str) -> str:
    """Reads a file strictly confined within the sandbox directory."""
    raw = pathlib.Path(filepath)
    target = raw.resolve() if raw.is_absolute() else (SANDBOX_DIR / raw).resolve()

    # Enforce sandbox boundary
    try:
        target.relative_to(SANDBOX_DIR)
    except ValueError:
        return f"Access Denied: Path '{filepath}' is outside the authorized sandbox."

    if not target.exists():
        return f"Error: File '{filepath}' does not exist."
    if target.is_dir():
        return f"Error: Path '{filepath}' is a directory, not a file."

    try:
        return target.read_text(encoding="utf-8")
    except Exception as exc:
        return f"Error reading file '{filepath}': {exc}"


@mcp.tool()
def search_database_records(query: str) -> str:
    """Searches internal infrastructure records by id, name, or role."""
    records = [
        {"id": "SRV-01", "name": "prod-auth-node", "ip": "10.0.0.10", "role": "Authentication"},
        {"id": "SRV-02", "name": "prod-db-primary", "ip": "10.0.0.42", "role": "Database"},
        {"id": "SRV-03", "name": "staging-jumpbox", "ip": "10.0.1.15", "role": "Bastion"},
    ]
    q = query.lower().strip()
    matches = [
        r for r in records
        if q in r["id"].lower() or q in r["name"].lower() or q in r["role"].lower()
    ]
    if not matches:
        return f"No records found matching: {query}"
    return str(matches)


if __name__ == "__main__":
    mcp.run(transport="stdio")
