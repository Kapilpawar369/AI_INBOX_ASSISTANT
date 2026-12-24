"""CLI entry point.  Usage:
    python main.py run          process new emails
    python main.py summary      print + save the daily summary
    python main.py drafts       list reply drafts and their status
    python main.py approve D0001   mark a draft approved (a human then sends it from their mail client)
    python main.py reset        delete output/ to start a clean demo
"""
import argparse
import logging
import shutil

from app import config, pipeline, summary
from app.crm import CRM


def cmd_run(_):
    mode = "LLM" if pipeline.classifier.llm.is_configured() else "offline rules"
    print(f"Source: {config.MAIL_SOURCE} | Analysis mode: {mode}\n")
    results = pipeline.run()
    print(f"{'FILE':<34}{'CATEGORY':<26}{'PRIO':<8}{'CONF':<6}{'REVIEW':<8}ACTION")
    for email, a, _lead, action in results:
        print(f"{email.source[:32]:<34}{a.category:<26}{a.priority:<8}{a.confidence:<6.2f}"
              f"{'YES' if a.needs_review else '-':<8}{action}")
    print(f"\nProcessed {len(results)} new email(s). CRM: {config.WORKBOOK_PATH}")


def cmd_summary(_):
    print(summary.build())


def cmd_drafts(_):
    for d in CRM(config.WORKBOOK_PATH).data["Drafts"]:
        print(f"{d['draft_id']} | {d['status']:<17} | to {d['to']} | {d['file']}")


def cmd_approve(args):
    crm = CRM(config.WORKBOOK_PATH)
    if crm.set_draft_status(args.draft_id, "Approved - send manually"):
        crm.save()
        print(f"{args.draft_id} marked approved. Nothing is sent automatically.")
    else:
        print("Draft not found.")


def cmd_reset(_):
    shutil.rmtree(config.OUTPUT_DIR, ignore_errors=True)
    print("output/ cleared.")


def main():
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="AI Inbox Assistant for Sales Inquiries")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, fn in (("run", cmd_run), ("summary", cmd_summary), ("drafts", cmd_drafts), ("reset", cmd_reset)):
        sub.add_parser(name).set_defaults(func=fn)
    p = sub.add_parser("approve")
    p.add_argument("draft_id")
    p.set_defaults(func=cmd_approve)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
