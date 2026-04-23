"""LEC Intelligence OS — Tool Registry"""
from tools.web_search import WebSearchTool
from tools.python_repl import PythonREPLTool
from tools.knowledge_base import KnowledgeBaseTool
from tools.document_qa import DocumentQATool
from tools.calendar_email import CalendarEmailTool
from tools.wikipedia import WikipediaLookupTool

__all__ = [
    "WebSearchTool",
    "PythonREPLTool",
    "KnowledgeBaseTool",
    "DocumentQATool",
    "CalendarEmailTool",
    "WikipediaLookupTool",
]

def get_all_tools() -> dict:
    return {
        "web_search":     WebSearchTool(),
        "python_repl":    PythonREPLTool(),
        "knowledge_base": KnowledgeBaseTool(),
        "document_qa":    DocumentQATool(),
        "calendar_email": CalendarEmailTool(),
        "wikipedia":      WikipediaLookupTool(),
    }