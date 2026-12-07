# Step 3 - LLM layer

```
Agent   ->  Tools   ->  SQL 
                    ->  RAG search
                    ->  API
```

I build this architecture with Pydantic AI and an OpenAI GPT model. A single agent decides which tools to call, and each tool returns its data together with its source.