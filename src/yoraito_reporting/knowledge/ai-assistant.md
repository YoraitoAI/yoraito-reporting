# The AI assistant

## How do I turn the AI assistant on
Use the AI assistant switch at the bottom of the sidebar. It is off by default. When it is on, a small round chat icon appears at the bottom right; click it to open the chat. Switching it off hides the icon and stops anything being sent. If the switch says "Not set up", the person who runs the server has to add the OpenRouter key and model first (OPENROUTER_API_KEY and OPENROUTER_MODEL in a .env file) and restart. Users never type or see a key.

## What can the assistant answer
It can explain how to do a task in the app, summarize the report on screen, explain variances and checks, and answer general finance and accounting questions. It answers company questions only from the report's own figures, and app questions from this guide.

## Does the AI see my data
When the assistant is on, your question, the recent conversation, a text summary of the figures the app calculated for the active report, and a few relevant sections of this guide are sent to OpenRouter and billed to the server's key. The key itself is never sent to the browser. Switch the assistant off in the sidebar to stop that.

## Does the AI do the maths
No. The server rebuilds the figures from the saved dataset using the app's own calculations and gives the AI only a text summary. The AI is told to quote those numbers exactly and never to calculate or estimate. If an answer contains a number that is not in the report, the chat shows a note telling you to check it.

## Why did the assistant say it does not have a figure
It only sees a summary: the biggest lines, the groups, the monthly trend, the scorecard, the checks, and the detail of any line you name in your question. If a line is not in that summary, ask about it by name, or look on the matching page of the app.
