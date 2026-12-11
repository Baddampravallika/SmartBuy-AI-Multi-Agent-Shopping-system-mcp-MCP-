# SmartBuy AI — Multi-Agent Shopping Assistant

A Python + Streamlit project demonstrating five cooperating shopping agents:
1. Product Search Agent
2. Price Comparison Agent
3. Competitor Analysis Agent
4. Discount Agent
5. Recommendation Agent

An optional MCP server exposes search, comparison and discount-inspection tools.

## Requirements
- Python 3.10+
- Internet connection for live Google Shopping search
- SerpAPI key for live search (optional; demo mode works without it)

## Setup (Windows PowerShell)

```powershell
cd SmartBuy_AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and add your key:
`SERPAPI_API_KEY=your_key_here`

Run the Streamlit app:
```powershell
streamlit run app.py
```

Select **Demo data** to test without an API key. Select **Auto** to use live search when a key exists and otherwise fall back to demo data.

## Run the MCP server

```powershell
python mcp_server.py
```

The MCP server uses stdio transport. Configure it in an MCP-compatible client using the absolute path to your Python executable and `mcp_server.py` as the script argument. Run it from this project directory so imports and `.env` resolve correctly.

Example conceptual MCP client configuration:
```json
{
  "mcpServers": {
    "smartbuy": {
      "command": "C:/path/to/SmartBuy_AI/.venv/Scripts/python.exe",
      "args": ["C:/path/to/SmartBuy_AI/mcp_server.py"]
    }
  }
}
```

## Project structure

```text
SmartBuy_AI/
├── app.py
├── mcp_server.py
├── requirements.txt
├── .env.example
├── README.md
├── agents/
│   ├── orchestrator.py
│   ├── product_search_agent.py
│   ├── price_comparison_agent.py
│   ├── competitor_analysis_agent.py
│   ├── discount_agent.py
│   └── recommendation_agent.py
└── services/
    └── product_search.py
```

## Important limitations and production improvements

- Google Shopping results depend on RapidAPI availability, account limits, region and the returned listings.
- Retailer-specific APIs/affiliate feeds are preferable for production. Respect each provider's terms, rate limits and robots/access rules; do not scrape sites in violation of their terms.
- Search result titles are not proof that two listings are the exact same SKU. Production matching should use GTIN/EAN/UPC, manufacturer part number, model, storage, colour and other variant attributes. The current app intentionally labels uncertain matches as possible.
- A listed MRP or percentage-off badge is not proof of a genuine discount. Genuine validation requires trustworthy historical price observations for the same SKU and seller.
- The demo listings and prices are fictional. `example.com` links are placeholders, not retailers.
- Recommendations are decision support, not a guarantee of seller authenticity, warranty, delivery or final checkout price.
- Before deployment, add caching, retries, structured logs, tests, secure secrets management, user consent for notifications, and provider-specific integrations.
