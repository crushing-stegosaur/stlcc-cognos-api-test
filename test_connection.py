#!/usr/bin/env python3
"""
STLCC Cognos API — Connection Test Script

Run this script to verify that your API key and base URL are configured
correctly and that you can reach the Cognos server.

Usage:
    python test_connection.py
"""

import sys
import json
import logging

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from cognos_client import CognosClient, CognosAPIError

console = Console()

# Configure logging — set to DEBUG for verbose HTTP details
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)


def print_header():
    console.print()
    console.print(
        Panel.fit(
            "[bold cyan]STLCC Cognos API — Connection Test[/bold cyan]\n"
            "[dim]Testing API key authentication and server connectivity[/dim]",
            border_style="bright_blue",
            padding=(1, 4),
        )
    )
    console.print()


def test_connectivity(client: CognosClient):
    """Step 1: Can we reach the server at all?"""
    console.rule("[bold]Step 1: Server Reachability[/bold]")
    results = client.test_connection()

    table = Table(box=box.ROUNDED, show_header=False, padding=(0, 2))
    table.add_column("Field", style="bold")
    table.add_column("Value")

    table.add_row("Base URL", results["base_url"])
    table.add_row("Timestamp", results["timestamp"])

    if results["reachable"]:
        table.add_row("Reachable", "[green]✓ Yes[/green]")
        table.add_row("HTTP Status", str(results["status_code"]))
        if results["server_info"]:
            info = results["server_info"]
            if isinstance(info, dict):
                info = json.dumps(info, indent=2)
            table.add_row("Server Info", str(info)[:200])
    else:
        table.add_row("Reachable", "[red]✗ No[/red]")
        table.add_row("Error", f"[red]{results['error']}[/red]")

    console.print(table)
    console.print()
    return results["reachable"]


def test_authentication(client: CognosClient):
    """Step 2: Can we authenticate with the API key?"""
    console.rule("[bold]Step 2: API Key Authentication[/bold]")

    try:
        session_info = client.login()
        console.print("[green]✓ Authentication successful![/green]")
        if session_info:
            console.print(
                Panel(
                    json.dumps(session_info, indent=2, default=str),
                    title="Session Info",
                    border_style="green",
                    expand=False,
                )
            )
        return True
    except CognosAPIError as exc:
        console.print(f"[red]✗ Authentication failed:[/red] {exc}")
        if exc.status_code:
            console.print(f"  HTTP Status: {exc.status_code}")
        if exc.response_body:
            console.print(f"  Response: {exc.response_body[:300]}")
        return False


def test_list_content(client: CognosClient):
    """Step 3: Can we list content?"""
    console.rule("[bold]Step 3: List Content (smoke test)[/bold]")

    try:
        content = client.list_content()
        console.print("[green]✓ Content listing successful![/green]")

        # Try to display a summary
        if isinstance(content, dict):
            items = content.get("content", content.get("data", []))
            if isinstance(items, list):
                console.print(f"  Found [cyan]{len(items)}[/cyan] top-level items.")
                for item in items[:10]:
                    name = item.get("defaultName", item.get("name", "unnamed"))
                    item_type = item.get("type", "unknown")
                    console.print(f"    • {name} [dim]({item_type})[/dim]")
                if len(items) > 10:
                    console.print(f"    [dim]... and {len(items) - 10} more[/dim]")
            else:
                console.print(Panel(json.dumps(content, indent=2, default=str)[:500]))
        return True
    except CognosAPIError as exc:
        console.print(f"[yellow]⚠ Content listing failed:[/yellow] {exc}")
        return False


def main():
    print_header()

    # --- Initialize client ---
    try:
        client = CognosClient()
    except CognosAPIError as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        console.print(
            "\n[dim]Hint: Copy .env.example to .env and fill in your "
            "API key and base URL.[/dim]"
        )
        sys.exit(1)

    console.print(f"[dim]Target:[/dim]  {client.base_url}")
    console.print(f"[dim]API Key:[/dim] {client.api_key[:4]}{'*' * (len(client.api_key) - 4)}")
    console.print()

    # --- Run tests ---
    results = {}

    results["connectivity"] = test_connectivity(client)
    console.print()

    if results["connectivity"]:
        results["authentication"] = test_authentication(client)
        console.print()

        if results["authentication"]:
            results["content_listing"] = test_list_content(client)
            console.print()

            # Clean up session
            client.logout()
            console.print("[dim]Session closed.[/dim]")
    else:
        console.print(
            "[yellow]Skipping authentication and content tests — "
            "server is not reachable.[/yellow]\n"
        )

    # --- Summary ---
    console.print()
    console.rule("[bold]Summary[/bold]")
    summary_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    summary_table.add_column("Test", style="bold")
    summary_table.add_column("Result")

    for test_name, passed in results.items():
        label = test_name.replace("_", " ").title()
        status = "[green]PASS[/green]" if passed else "[red]FAIL[/red]"
        summary_table.add_row(label, status)

    console.print(summary_table)
    console.print()

    if all(results.values()):
        console.print(
            "[bold green]All tests passed![/bold green] "
            "Your Cognos API connection is working. 🎉"
        )
    else:
        console.print(
            "[bold yellow]Some tests failed.[/bold yellow] "
            "Check the output above for details."
        )
        console.print(
            "\n[dim]Common issues:\n"
            "  • Wrong base URL — check your Cognos instance URL\n"
            "  • Invalid API key — regenerate in Cognos admin\n"
            "  • Network/VPN — make sure you can reach the server\n"
            "  • Auth payload format — your Cognos may use a different login schema[/dim]"
        )

    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
