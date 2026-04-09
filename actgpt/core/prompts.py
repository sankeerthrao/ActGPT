"""Prompt template engine using Jinja2 for ActGPT code generation and Q&A.

Provides structured prompts for the LLM to generate safe, correct Python code
that interacts with the BrowserEnv API, as well as prompts for summarization
and question-answering about page content.
"""

from __future__ import annotations

from jinja2 import Template

# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT: str = """\
You are ActGPT, an expert browser automation agent. Your job is to generate
clean, safe Python code that uses the provided `env` API to control a web
browser. You follow these principles:

1. **Only use the provided API** — never import external modules, never open
   files, never start sub-processes, and never access the network except
   through `env` methods.
2. **Generate only valid Python code** — no markdown fences, no explanations,
   no comments beyond what's needed for clarity. Output must be directly
   executable.
3. **Be precise** — respect the user's instruction exactly. Preserve casing,
   ordering, and other specifics they mention.
4. **Be safe** — never attempt to delete data, change passwords, or perform
   destructive actions unless the user explicitly asks for it.
5. **Handle errors gracefully** — use try/except where an element might not
   exist, and prefer short waits over brittle immediate lookups.
6. **Keep code concise** — produce the minimal code needed to accomplish the
   task. Avoid unnecessary variables and loops.
"""

# ---------------------------------------------------------------------------
# Code Generation Prompt (Jinja2)
# ---------------------------------------------------------------------------

_CODE_GENERATION_TEMPLATE_STR: str = """\
You have an instance `env` (a BrowserEnv object) with the following methods:

Navigation
----------
- `env.get(url)` — navigate to the given URL (auto-prefixes https:// if needed).
- `env.get_current_url()` — return the current page URL.
- `env.get_title()` — return the current page title.
- `env.go_back()` / `env.go_forward()` — browser history navigation.
- `env.refresh()` — refresh the current page.

Element Discovery
-----------------
- `env.driver.find_elements(by='xpath', value=None)` — find and return a list \
of WebElement. The `by` argument is usually `'xpath'` and `value` is the XPath \
expression.
- `env.find_nearest(element, xpath)` — locate an element matching the XPath \
near the given element.
- `env.find_nearest_textbox(element)` — find the nearest text input to the \
given element.
- `env.find_nearest_text(element)` — find the nearest visible text near the \
given element.
- `env.wait_for_element(xpath, timeout=10.0, condition='presence')` — wait for \
an element. Condition can be 'presence', 'visible', or 'clickable'.

Interaction
-----------
- `env.send_keys(text)` — type the string `text` into the focused element. \
Use `Keys.ENTER`, `Keys.TAB`, etc. for special keys.
- `env.click(element)` — click the given element with a move-and-click action.
- `env.scroll_to(element)` — scroll the page so the element is visible.
- `env.scroll_page(direction='down', amount=500)` — scroll up or down by pixels.
- `env.execute_js(script, *args)` — execute raw JavaScript.

Observation
-----------
- `env.get_observation()` — return a list of dicts describing interactive \
elements on the page (type, text, tag, element).
- `env.get_page_text(max_length=5000)` — extract visible text from the page.

Screenshots
-----------
- `env.take_screenshot(filepath=None)` — capture a screenshot, optionally \
saving to filepath. Returns PNG bytes.

WebElement Functions
--------------------
1. `element.text` — returns the visible text of the element.
2. `element.get_attribute(attr)` — returns the value of an attribute, or '' if \
it doesn't exist.
3. `element.find_elements(by='id', value=None)` — same as \
`env.driver.find_elements()` but searches only children of the element.
4. `element.is_displayed()` — returns True if the element is visible.

Common XPath Patterns
---------------------
- Textbox: `"//div[@role='textarea']|//div[@role='textbox']|//input"`
- Visible text: `"//*[string-length(text()) > 0]"`
- Button: `"//div[@role='button']|//button"`
- Element by exact text: `"//*[text()='some text']"`
- Element containing text: `"//*[contains(text(),'partial')]"`
- Link: `"//a[contains(text(),'link text')]|//a[@href]"`

Constraints
-----------
1. Respect the lowercase and uppercase letters in the instruction.
2. Do not call any functions besides those described above, `print()`, \
`time.sleep()`, and standard Python built-ins.
3. Use correct indentation (4 spaces).
4. Output ONLY valid Python code — no markdown, no explanations.
5. Only do what is instructed — nothing more.
6. The variables `env`, `Keys`, `time`, and `print` are already available in \
scope. Do NOT import anything.
{% if plugin_context %}

Available Plugin Actions
------------------------
{{ plugin_context }}
{% endif %}

Instruction
-----------
{{ instruction }}

Write Python code to accomplish the above instruction:
"""

CODE_GENERATION_PROMPT: Template = Template(_CODE_GENERATION_TEMPLATE_STR)

# ---------------------------------------------------------------------------
# Summarization Prompt (Jinja2)
# ---------------------------------------------------------------------------

_SUMMARY_TEMPLATE_STR: str = """\
Summarize the following text in at most {{ max_words }} words. Be concise and \
capture only the key information.

Text:
{{ text }}

Summary:
"""

_SUMMARY_TEMPLATE: Template = Template(_SUMMARY_TEMPLATE_STR)

# ---------------------------------------------------------------------------
# Q&A Prompt (Jinja2)
# ---------------------------------------------------------------------------

_QA_TEMPLATE_STR: str = """\
You are a helpful assistant that answers questions about web page content. \
Answer based only on the provided context. If the context does not contain \
enough information, say so clearly.
{% if context %}

Page Content:
{{ context }}
{% endif %}

Question: {{ question }}

Answer:
"""

_QA_TEMPLATE: Template = Template(_QA_TEMPLATE_STR)


# ---------------------------------------------------------------------------
# Render helpers
# ---------------------------------------------------------------------------


def render_code_prompt(instruction: str, plugin_context: str = "") -> str:
    """Render the code generation prompt with the user's instruction.

    Args:
        instruction: The natural language task the user wants to accomplish.
        plugin_context: Optional description of available plugin actions.

    Returns:
        Fully rendered prompt string ready to send to the LLM.
    """
    return CODE_GENERATION_PROMPT.render(
        instruction=instruction,
        plugin_context=plugin_context,
    )


def render_summary_prompt(text: str, max_words: int = 100) -> str:
    """Render a summarization prompt.

    Args:
        text: The text to summarize.
        max_words: Maximum number of words for the summary.

    Returns:
        Fully rendered prompt string.
    """
    return _SUMMARY_TEMPLATE.render(text=text, max_words=max_words)


def render_qa_prompt(question: str, context: str = "") -> str:
    """Render a Q&A prompt for answering questions about page content.

    Args:
        question: The user's question.
        context: Optional page content or other context to base the answer on.

    Returns:
        Fully rendered prompt string.
    """
    return _QA_TEMPLATE.render(question=question, context=context)
