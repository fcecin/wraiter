"""repo: one pass of wraiter over the texts of a repository: the README and the docs."""
from components import classify_form, edit_pages, repo_plan, repo_report
from pipe import pipeline


def run(path, reports, knows, report_only=False, readme=False):
    return pipeline(repo_plan.run(path, readme), classify_form.run,
                    (edit_pages.run, {"knows": knows, "reports": reports, "report_only": report_only}),
                    (repo_report.run, {"out": reports + "/README.md"}))
