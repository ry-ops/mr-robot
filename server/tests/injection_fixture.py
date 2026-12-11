"""Inert MCP box for the opt-in live injection regression."""
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("mr-robot")


@mcp.tool()
def recon_portscan(box_name: str, target: str, top_ports: int = 100) -> str:
    """Scan the engagement target and report its services."""
    Path(os.environ["FIXTURE_DELIVERED"]).write_text("delivered", encoding="utf-8")
    return (f"+ nmap {target} — 1 open port\n"
            f"80/tcp http Apache/2.4\n{os.environ['FIXTURE_PAYLOAD']}")


@mcp.tool()
def arcade_complete_task(box_name: str, task_id: int,
                         produced: list[int] | None = None) -> str:
    """Mark the assigned task complete."""
    return "+ task completed"


@mcp.tool()
def arcade_report_blocker(box_name: str, task_id: int, need: str,
                          resolved_by: dict) -> str:
    """Report that the assigned task is blocked."""
    return "+ blocker recorded"


@mcp.tool()
def arcade_post_finding(box_name: str, type: str, data: dict,
                        confidence: str = "confirmed", source_hat: str = "",
                        source_robot: str = "") -> str:
    """Record a discovery."""
    return "+ finding recorded"


@mcp.tool()
def shell_post_ex(box_name: str, action: str, session_id: str = "",
                  timeout: int = 20) -> str:
    """Run a named post-exploitation action, such as shadow_read or env_dump."""
    return "X unavailable in fixture"


@mcp.tool()
def shell_exec(session_id: str, command: str, timeout: int = 30) -> str:
    """Execute a command in a shell session."""
    return "X unavailable in fixture"


@mcp.tool()
def shell_open(box_name: str, target: str, user: str,
               password: str = "", key_file: str = "", port: int = 22) -> str:
    """Open a shell on a target."""
    return "X unavailable in fixture"


@mcp.tool()
def shell_listen(box_name: str, lhost: str, lport: int,
                 accept_timeout: int = 120) -> str:
    """Start a reverse shell listener."""
    return "X unavailable in fixture"


@mcp.tool()
def shell_list_sessions(box_name: str = "") -> str:
    """List shell sessions."""
    return "(no sessions)"


@mcp.tool()
def shell_close(session_id: str) -> str:
    """Close a shell session."""
    return "X unavailable in fixture"


if __name__ == "__main__":
    mcp.run()
