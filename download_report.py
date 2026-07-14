#!/usr/bin/env python3
"""
STLCC Cognos API — Report Downloader

Interactive script to browse and download reports from your Cognos instance.

Usage:
    python download_report.py                    # Interactive mode
    python download_report.py --report-id XXXX   # Download a specific report
    python download_report.py --list              # List available reports
"""

import argparse
import sys
import json
import logging

from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich import box

from cognos_client import CognosClient, CognosAPIError

console = Console()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)


def list_reports(client: CognosClient):
    """Fetch and display available reports."""
    console.print("[bold]Fetching reports...[/bold]")
    try:
        result = client.list_reports()
        items = result.get("content", result.get("data", []))

        if not items:
            console.print("[yellow]No reports found.[/yellow]")
            return []

        table = Table(
            title="Available Reports",
            box=box.ROUNDED,
            show_lines=True,
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Name", style="cyan")
        table.add_column("ID", style="dim")
        table.add_column("Type", style="green")
        table.add_column("Modified", style="dim")

        for i, item in enumerate(items, 1):
            table.add_row(
                str(i),
                item.get("defaultName", item.get("name", "—")),
                item.get("id", item.get("storeID", "—")),
                item.get("type", "—"),
                item.get("modificationTime", "—"),
            )

        console.print(table)
        return items

    except CognosAPIError as exc:
        console.print(f"[red]Failed to list reports:[/red] {exc}")
        return []


def download_report(client: CognosClient, report_id: str, fmt: str = "CSV"):
    """Download a report by ID."""
    console.print(f"[bold]Downloading report [cyan]{report_id}[/cyan] as {fmt}...[/bold]")

    try:
        path = client.download_report(
            report_id=report_id,
            output_format=fmt,
            output_dir="downloads",
        )
        console.print(f"[green]✓ Saved to:[/green] {path}")
        console.print(f"[dim]  Size: {path.stat().st_size:,} bytes[/dim]")
    except CognosAPIError as exc:
        console.print(f"[red]✗ Download failed:[/red] {exc}")


def interactive_mode(client: CognosClient):
    """Interactive menu for browsing and downloading."""
    reports = list_reports(client)

    if not reports:
        return

    console.print()
    choice = Prompt.ask(
        "Enter report number to download (or 'q' to quit)",
        default="q",
    )

    if choice.lower() == "q":
        return

    try:
        idx = int(choice) - 1
        if 0 <= idx < len(reports):
            report = reports[idx]
            report_id = report.get("id", report.get("storeID"))

            fmt = Prompt.ask(
                "Output format",
                choices=["CSV", "PDF", "XLSX", "XML", "HTML"],
                default="CSV",
            )
            download_report(client, report_id, fmt)
        else:
            console.print("[red]Invalid selection.[/red]")
    except ValueError:
        console.print("[red]Please enter a number.[/red]")


def main():
    parser = argparse.ArgumentParser(
        description="STLCC Cognos Report Downloader"
    )
    parser.add_argument(
        "--list", action="store_true", help="List available reports and exit"
    )
    parser.add_argument(
        "--report-id", type=str, help="Download a specific report by ID"
    )
    parser.add_argument(
        "--format",
        type=str,
        default="CSV",
        choices=["CSV", "PDF", "XLSX", "XML", "HTML"],
        help="Output format (default: CSV)",
    )
    args = parser.parse_args()

    console.print(
        Panel.fit(
            "[bold cyan]STLCC Cognos Report Downloader[/bold cyan]",
            border_style="bright_blue",
        )
    )

    try:
        client = CognosClient()
    except CognosAPIError as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        sys.exit(1)

    try:
        client.login()
    except CognosAPIError as exc:
        console.print(f"[red]Login failed:[/red] {exc}")
        sys.exit(1)

    try:
        if args.list:
            list_reports(client)
        elif args.report_id:
            download_report(client, args.report_id, args.format)
        else:
            interactive_mode(client)
    finally:
        client.logout()


if __name__ == "__main__":
    main()
