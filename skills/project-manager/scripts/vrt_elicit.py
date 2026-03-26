import sys
import json
import os

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt, IntPrompt
except ImportError:
    # Fallback to standard print/input if rich is not available (though we checked it is)
    class FakeConsole:
        def print(self, *args, **kwargs): print(*args)
    Console = FakeConsole
    Panel = lambda x, **k: x
    Prompt = type('Prompt', (), {'ask': lambda m, **k: input(f"{m}: ")})
    IntPrompt = type('IntPrompt', (), {'ask': lambda m, **k: int(input(f"{m}: "))})

console = Console()

def run_elicit(json_data):
    try:
        questions = json.loads(json_data)
    except Exception as e:
        console.print(f"[red]Error parsing JSON questions: {e}[/red]")
        return

    answers = {}
    
    for q in questions:
        q_type = q.get("type", "input")
        name = q.get("name", "unnamed")
        message = q.get("message", "")
        choices = q.get("choices", [])
        default_idx = q.get("default", 0)

        console.print("\n" + "="*50)
        if q_type == "list":
            console.print(Panel(f"[bold cyan]{message}[/bold cyan]", title="决策点", expand=False))
            
            table = Table(show_header=True, header_style="bold magenta")
            table.add_column("编号", style="dim", width=6)
            table.add_column("选项", min_width=20)
            table.add_column("说明")

            for i, choice in enumerate(choices):
                marker = "[green]●[/green]" if i == default_idx else " "
                table.add_row(
                    f"{marker} {i+1}", 
                    choice.get("name"), 
                    choice.get("description", choice.get("value", ""))
                )
            
            console.print(table)
            console.print(f"[dim]默认选项: {default_idx + 1}[/dim]")
            
            choice_val = IntPrompt.ask(
                "请选择编号", 
                choices=[str(i+1) for i in range(len(choices))],
                default=default_idx + 1
            )
            
            selected = choices[choice_val - 1]
            answers[name] = selected.get("value")
            console.print(f"已选择: [bold green]{selected.get('name')}[/bold green]")

        else:
            # Simple text input
            val = Prompt.ask(f"[bold cyan]{message}[/bold cyan]")
            answers[name] = val

    console.print("\n" + "="*50)
    console.print("[bold green]✅ 需求收集完成！[/bold green]")
    console.print(json.dumps(answers, indent=2, ensure_ascii=False))
    
    # In a real workflow, we would save this to a file or pipe it
    return answers

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Load from file or string
        content = sys.argv[1]
        if os.path.exists(content):
            with open(content, 'r') as f:
                content = f.read()
        run_elicit(content)
    else:
        # Read from stdin
        if not sys.stdin.isatty():
            run_elicit(sys.stdin.read())
        else:
            console.print("[yellow]Usage: python3 vrt_elicit.py '<json_questions>' or pipe json[/yellow]")
