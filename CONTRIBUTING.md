# Contributing to LEC Intelligence OS

Thank you for considering contributing to LEC Intelligence OS! This document provides guidelines and instructions for contributing.

## Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Follow the project's coding standards
- Document your changes

## Getting Started

### 1. Set Up Development Environment

```bash
# Clone the repository
git clone <repository-url>
cd lec-intelligence-os

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies with dev tools
pip install -r requirements.txt
pip install -e ".[dev]"
```

### 2. Configure Pre-commit Hooks

```bash
# Install pre-commit
pip install pre-commit

# Setup hooks
pre-commit install

# Run manually
pre-commit run --all-files
```

## Development Workflow

### Code Style

We follow **PEP 8** with tool enforcement:

**Auto-format code:**
```bash
# Format with Black
black .

# Sort imports with isort
isort .
```

**Check code quality:**
```bash
# Type checking
mypy agent/ api/ tools/

# Linting
flake8 . --max-line-length=88

# All checks combined
make lint  # See Makefile
```

### Type Hints

**Required for all functions:**
```python
# ✅ Good
def process_message(message: str, session_id: str) -> dict[str, Any]:
    """Process user message and return response."""
    pass

# ❌ Bad
def process_message(message, session_id):
    pass
```

### Docstrings

Use Google-style docstrings:

```python
def authenticate_user(username: str, password: str) -> str:
    """Generate JWT token for authenticated user.
    
    Args:
        username: User's login name
        password: User's password
        
    Returns:
        JWT access token
        
    Raises:
        HTTPException: If credentials invalid
        
    Example:
        >>> token = authenticate_user("admin", "password123")
        >>> token.startswith("eyJ")
        True
    """
    # implementation
```

### Testing

**Unit Tests:**
```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/unit/test_runner.py -v

# Run with coverage
pytest --cov=agent --cov=api --cov-report=html
```

**Write tests for:**
- New tools or features
- Bug fixes (regression test first)
- API endpoints
- Edge cases

**Test structure:**
```python
# tests/unit/test_runner.py

import pytest
from agent.runner import AgentRunner

@pytest.fixture
async def runner():
    return AgentRunner()

@pytest.mark.asyncio
async def test_simple_query(runner):
    """Test basic query execution."""
    result = await runner.run("Hello")
    assert "reply" in result
    assert isinstance(result["latency_ms"], float)
```

## Making Changes

### 1. Create Feature Branch

```bash
# Feature development
git checkout -b feature/add-new-tool

# Bug fixes
git checkout -b fix/cors-headers

# Documentation
git checkout -b docs/update-readme
```

### 2. Commit Messages

Follow conventional commits:

```
feat: Add document summarization tool
^    ^
|    |
|    +-- Summary in present tense
+------- Type: feat, fix, docs, style, test, chore

fix: Resolve token streaming timeout issue

docs: Update API documentation

test: Add integration tests for chat endpoint

style: Format code with black

chore: Update dependencies
```

### 3. Push & Create Pull Request

```bash
git push origin feature/add-new-tool
```

**Pull Request Template:**
```markdown
## Description
Brief summary of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Breaking change

## Testing
- [ ] Tests pass locally
- [ ] Coverage maintained (>80%)
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guidelines
- [ ] Docstrings added
- [ ] No breaking changes documented
- [ ] README updated if needed
```

## Adding New Tools

### 1. Create Tool Class

```python
# tools/new_tool.py

from typing import Optional
from pydantic import BaseModel
from tools.base import Tool, ToolResult

class NewTool(Tool):
    """Description of what this tool does."""
    
    name = "new_tool"
    description = "Detailed description for LLM"
    
    async def run(self, query: str, step_id: int) -> ToolResult:
        """Execute the tool.
        
        Args:
            query: User's request/input
            step_id: Execution step number
            
        Returns:
            ToolResult with status, output, and metadata
        """
        try:
            # Implementation
            output = self._process(query)
            return ToolResult(
                status="success",
                output=output,
                metadata={"step_id": step_id}
            )
        except Exception as e:
            return ToolResult(
                status="error",
                error=str(e)
            )
    
    def _process(self, query: str) -> str:
        """Internal processing logic."""
        pass
```

### 2. Register Tool

```python
# agent/runner.py

from tools.new_tool import NewTool

_ALL_TOOLS = [
    WebSearchTool(),
    NewTool(),  # Add here
    # ... other tools
]
```

### 3. Add Tests

```python
# tests/unit/tools/test_new_tool.py

@pytest.mark.asyncio
async def test_new_tool_success():
    tool = NewTool()
    result = await tool.run("test query", step_id=1)
    assert result.status == "success"
    assert result.output is not None
```

## Documentation

### Update README
- New features/tools
- Configuration options
- API changes

### Update ARCHITECTURE.md
- Major design changes
- New components
- Performance implications

### API Documentation
- Docstrings on endpoints
- Update `/docs` examples
- Include error cases

## Performance Guidelines

- **Avoid blocking calls** → Use `async/await`
- **Cache expensive operations** → Conversation memory
- **Parallel execution** → `asyncio.gather()`
- **Monitor costs** → Use CostTracker
- **Optimize queries** → Reduce token usage

## Security Checklist

Before committing:
- [ ] No hardcoded secrets/API keys
- [ ] Input validation on all endpoints
- [ ] Error messages don't leak sensitive info
- [ ] No SQL injection vectors (if using DB)
- [ ] CORS properly configured
- [ ] Authentication required for sensitive endpoints

## Release Process

### Versioning (Semantic)
```
MAJOR.MINOR.PATCH
- MAJOR: Breaking changes
- MINOR: New features (backward compatible)
- PATCH: Bug fixes
```

### Creating Release
```bash
# Update version
vi setup.py  # or pyproject.toml

# Tag release
git tag -a v1.2.3 -m "Release 1.2.3"

# Push tag
git push origin v1.2.3
```

## Reporting Issues

Use GitHub Issues with template:

**Title:** Clear, concise description

**Description:**
```markdown
## Bug Description
What is the problem?

## Reproduction Steps
1. Step 1
2. Step 2
3. See error

## Expected Behavior
What should happen?

## Actual Behavior
What actually happens?

## Environment
- Python version:
- OS:
- Dependencies (pip freeze):

## Screenshots/Logs
Attach relevant logs or screenshots
```

## Questions?

- Check existing issues/discussions
- Review ARCHITECTURE.md for system design
- Read docstrings and comments
- Open a discussion for questions

## License

By contributing, you agree your contributions are licensed under the MIT License.

---

**Thank you for contributing to LEC Intelligence OS!** 🚀
