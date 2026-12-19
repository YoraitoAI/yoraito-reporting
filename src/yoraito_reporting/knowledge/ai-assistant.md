# The AI assistant

## How do I turn the AI assistant on
Use the AI assistant switch at the bottom of the sidebar. It is off by default. When it is on, a small round chat icon appears at the bottom right; click it to open the chat. Switching it off hides the icon and stops anything being sent. If the switch says "Not set up", click "AI settings" under it (or turn the switch on) and choose a model: Ollama for a model on this computer, an OpenAI or OpenAI-compatible service such as OpenRouter, or Anthropic. Paste the API key there if the service needs one; it is saved only on this computer and never shown again. A server can instead set OPENROUTER_API_KEY and OPENROUTER_MODEL, and that key is then used.

## What can the assistant answer
It can explain how to do a task in the app, summarize the report on screen, explain variances and checks, and answer general finance and accounting questions. It answers company questions only from the report's own figures, and app questions from this guide.

## Does the AI see my data
When the assistant is on, your question, the recent conversation, a text summary of the figures the app calculated for the active report, and a few relevant sections of this guide are sent to the model chosen in AI settings (or to OpenRouter, when the server set its own key). With Ollama nothing leaves this computer. The key itself is never sent to the browser. Switch the assistant off in the sidebar to stop that.

## Does the AI do the maths
No. The server rebuilds the figures from the saved dataset using the app's own calculations and gives the AI only a text summary. The AI is told to quote those numbers exactly and never to calculate or estimate. If an answer contains a number that is not in the report, the chat shows a note telling you to check it.

## Why did the assistant say it does not have a figure
It only sees a summary: the biggest lines, the groups, the monthly trend, the scorecard, the checks, and the detail of any line you name in your question. If a line is not in that summary, ask about it by name, or look on the matching page of the app.
