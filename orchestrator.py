
from typing import TypedDict, List, Dict, Any, Optional

from langgraph.graph import StateGraph, START, END

from agents.product_search_agent import create_product_search_agent
from agents.price_comparison_agent import create_price_comparison_agent
from agents.competitor_analysis_agent import create_competitor_analysis_agent
from agents.discount_agent import create_discount_agent
from agents.recommendation_agent import create_recommendation_agent

from services.product_search import ProductSearchService



# =====================================================
# SHOPPING STATE
# =====================================================

class ShoppingState(TypedDict, total=False):

    # User input
    query: str
    budget: Optional[float]
    priority: str
    preferred_brand: Optional[str]

    # Product search
    products: List[Dict[str, Any]]
    search_source: str
    search_errors: List[str]

    # Product analysis
    comparison: Dict[str, Any]
    competitors: List[Dict[str, Any]]
    competitor_summary: Dict[str, Any]
    discounts: List[Dict[str, Any]]
    recommendations: List[Dict[str, Any]]
    recommendation_message: str

    # Logs
    agent_log: List[str]


# =====================================================
# SHOPPING ORCHESTRATOR
# =====================================================

class ShoppingOrchestrator:

    def __init__(self, search_service=None):

        # Initialize search service
        self.search_service = (
            search_service
            if search_service is not None
            else ProductSearchService()
        )

        # Initialize agents
        self.product_search_agent = (
            create_product_search_agent(self.search_service)
        )

        self.price_comparison_agent = (
            create_price_comparison_agent()
        )

        self.competitor_analysis_agent = (
            create_competitor_analysis_agent()
        )

        self.discount_agent = (
            create_discount_agent()
        )

        self.recommendation_agent = (
            create_recommendation_agent()
        )

        # Build graph
        self.app = self.build_graph()

    # =================================================
    # BUILD LANGGRAPH WORKFLOW
    # =================================================

    def build_graph(self):

        workflow = StateGraph(ShoppingState)

        # Register agents as graph nodes
        workflow.add_node(
            "product_search",
            self.product_search_agent
        )

        workflow.add_node(
            "price_comparison",
            self.price_comparison_agent
        )

        workflow.add_node(
            "competitor_analysis",
            self.competitor_analysis_agent
        )

        workflow.add_node(
            "discount_analysis",
            self.discount_agent
        )

        workflow.add_node(
            "recommendation",
            self.recommendation_agent
        )

        # Connect nodes
        workflow.add_edge(
            START,
            "product_search"
        )

        workflow.add_edge(
            "product_search",
            "price_comparison"
        )

        workflow.add_edge(
            "price_comparison",
            "competitor_analysis"
        )

        workflow.add_edge(
            "competitor_analysis",
            "discount_analysis"
        )

        workflow.add_edge(
            "discount_analysis",
            "recommendation"
        )

        workflow.add_edge(
            "recommendation",
            END
        )

        return workflow.compile()

    # =================================================
    # RUN WORKFLOW
    # =================================================

    def run(
        self,
        query: str,
        budget: Optional[float] = None,
        priority: str = "balanced",
        preferred_brand: Optional[str] = None
    ):

        if not query or not query.strip():
            raise ValueError(
                "Please enter a product search query."
            )

        # Initial state dictionary
        initial_state: ShoppingState = {

            "query": query.strip(),

            "budget": budget,

            "priority": priority,

            "preferred_brand": preferred_brand,

            "products": [],

            "search_source": "",

            "search_errors": [],

            "comparison": {},

            "competitors": [],

            "competitor_summary": {},

            "discounts": [],

            "recommendations": [],

            "recommendation_message": "",

            "agent_log": [],
        }

        # Execute LangGraph
        result = self.app.invoke(initial_state)

        return result
