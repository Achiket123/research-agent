import argparse
import os

from graph import run_research
from skills import list_skills


def main():
    parser = argparse.ArgumentParser(description="Run a market research agent")
    parser.add_argument("topic", help="What to research, e.g. 'AI resume builder startups'")
    parser.add_argument(
        "--skill",
        choices=list(list_skills().keys()),
        default=None,
        help="Force a specific research skill instead of letting the agent classify the topic",
    )
    args = parser.parse_args()

    os.makedirs("output", exist_ok=True)

    print(f"Starting research on: {args.topic}")
    final_state = run_research(args.topic, skill_override=args.skill)

    print(f"Skill used: {final_state.get('skill')}")
    print(f"Sources scraped: {len(final_state.get('scraped_pages', []))}")
    print(f"Companies extracted: {len(final_state.get('companies', []))}")
    print(f"Fact check notes: {len(final_state.get('fact_check_notes', []))}")
    print(f"Report saved to: {final_state.get('pdf_path')}")


if __name__ == "__main__":
    main()
