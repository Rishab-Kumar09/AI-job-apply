"""
Job Application Bot - Main Entry Point
Apply to 50 jobs/day on LinkedIn and Indeed automatically
Uses undetected-chromedriver to bypass Google detection
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.database import db
from platforms.linkedin import linkedin_bot
from platforms.indeed import indeed_bot
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def show_banner():
    """Display app banner"""
    console.print(Panel.fit(
        "[bold green]🚀 Job Application Bot[/bold green]\n"
        "[dim]Automate your job hunt on LinkedIn & Indeed[/dim]\n"
        "[cyan]Using undetected Chrome - Google login works![/cyan]",
        border_style="green"
    ))


def show_stats():
    """Display current statistics"""
    stats = db.get_stats()
    
    table = Table(title="📊 Application Stats")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Total Applications", str(stats["total_applications"]))
    table.add_row("LinkedIn", str(stats["linkedin"]))
    table.add_row("Indeed", str(stats["indeed"]))
    table.add_row("Failed", str(stats["failed"]))
    table.add_row("─" * 20, "─" * 10)
    table.add_row("Today - LinkedIn", str(stats["today_linkedin"]))
    table.add_row("Today - Indeed", str(stats["today_indeed"]))
    
    console.print(table)


def show_menu():
    """Display main menu"""
    console.print("\n[bold]What would you like to do?[/bold]\n")
    console.print("  [1] 🔵 Run LinkedIn bot")
    console.print("  [2] 🟠 Run Indeed bot")
    console.print("  [3] 🚀 Run BOTH (recommended)")
    console.print("  [4] 📊 View stats")
    console.print("  [5] ❌ Exit")
    console.print()


def run_linkedin(count: int = None):
    """Run LinkedIn bot"""
    console.print("\n[bold blue]Starting LinkedIn Bot...[/bold blue]\n")
    remaining = db.get_remaining_today("linkedin")
    target = min(count, remaining) if count else remaining
    
    if target <= 0:
        console.print("[yellow]Daily limit reached for LinkedIn![/yellow]")
        return
    
    linkedin_bot.run(max_applications=target)


def run_indeed(count: int = None):
    """Run Indeed bot"""
    console.print("\n[bold yellow]Starting Indeed Bot...[/bold yellow]\n")
    remaining = db.get_remaining_today("indeed")
    target = min(count, remaining) if count else remaining
    
    if target <= 0:
        console.print("[yellow]Daily limit reached for Indeed![/yellow]")
        return
    
    indeed_bot.run(max_applications=target)


def run_both():
    """Run both bots - 25 each for 50 total"""
    console.print("\n[bold green]Running Full Job Hunt Mode![/bold green]")
    console.print("[dim]Target: 25 LinkedIn + 25 Indeed = 50 applications[/dim]\n")
    
    # Run LinkedIn first
    run_linkedin(25)
    
    console.print("\n[dim]Switching to Indeed...[/dim]\n")
    
    # Then Indeed
    run_indeed(25)
    
    console.print("\n[bold green]✓ Daily job hunt complete![/bold green]")
    show_stats()


def main():
    """Main entry point"""
    show_banner()
    show_stats()
    
    while True:
        show_menu()
        
        try:
            choice = input("Enter choice (1-5): ").strip()
            
            if choice == "1":
                run_linkedin()
            elif choice == "2":
                run_indeed()
            elif choice == "3":
                run_both()
            elif choice == "4":
                show_stats()
            elif choice == "5":
                console.print("\n[cyan]Goodbye! Good luck with your job hunt! 🍀[/cyan]\n")
                break
            else:
                console.print("[red]Invalid choice. Try again.[/red]")
                
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted. Exiting...[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


if __name__ == "__main__":
    main()
