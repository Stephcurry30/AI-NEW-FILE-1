import os
import streamlit as st
import json
import time
import re
from agno.agent import Agent
from agno.models.ollama import Ollama
from dotenv import load_dotenv
from firecrawl import FirecrawlApp
from pydantic import BaseModel, Field
from typing import List, Optional
#Set up Pydantic schemas for structured data:

class PropertyDetails(BaseModel):
    address: str = Field(description="Full property address")
    price: Optional[str] = Field(description="Property price")
    bedrooms: Optional[str] = Field(description="Number of bedrooms")
    bathrooms: Optional[str] = Field(description="Number of bathrooms")
    square_feet: Optional[str] = Field(description="Square footage")
    property_type: Optional[str] = Field(description="Type of property")
    description: Optional[str] = Field(description="Property description")
    listing_url: Optional[str] = Field(description="Original listing URL")

class PropertyListing(BaseModel):
    properties: List[PropertyDetails] = Field(description="List of properties found")
    total_count: int = Field(description="Total number of properties found")
    source_website: str = Field(description="Website where properties were found")
    #Create DirectFirecrawlAgent for property search:
    class DirectFirecrawlAgent:
        def __init__(self, firecrawl_api_key: str, model_id: str = "gpt-oss:20b"):
            self.agent = Agent(
                model=Ollama(id=model_id),
                markdown=True,
                description="I am a real estate expert who helps find and analyze properties based on user preferences."
            )
            self.firecrawl = FirecrawlApp(api_key=firecrawl_api_key)

        def find_properties_direct(self, city: str, state: str, user_criteria: dict, selected_websites: list) -> dict:
            # Create URLs for selected websites
            search_urls = {
                "Zillow": f"https://www.zillow.com/homes/for_sale/{city_formatted}-{state_upper}/",
                "Realtor.com": f"https://www.realtor.com/realestateandhomes-search/{city_formatted}_{state_upper}/pg-1",
                "Trulia": f"https://www.trulia.com/{state_upper}/{city_trulia}/",
                "Homes.com": f"https://www.homes.com/homes-for-sale/{city_formatted}-{state_lower}/"
            }

            # Filter URLs based on selected websites
            urls_to_search = [url for site, url in search_urls.items() if site in selected_websites]
            #Create specialized agents:
            def create_sequential_agents(llm, user_criteria):
                property_search_agent = Agent(
                    name="Property Search Agent",
                    model=llm,
                    instructions="""
                    You are a property search expert. Your role is to find and extract property listings.

                    WORKFLOW:
                    1. SEARCH FOR PROPERTIES:
                       - Use the provided Firecrawl data to extract property listings
                       - Focus on properties matching user criteria
                       - Extract detailed property information

                    2. EXTRACT PROPERTY DATA:
                       - Address, price, bedrooms, bathrooms, square footage
                       - Property type, features, listing URLs
                       - Agent contact information
                    """
                )

                market_analysis_agent = Agent(
                    name="Market Analysis Agent",
                    model=llm,
                    instructions="""
                    You are a market analysis expert. Provide CONCISE market insights.

                    COVER:
                    1. Market Condition: Buyer's/seller's market, price trends
                    2. Key Neighborhoods: Brief overview of areas where properties are located
                    3. Investment Outlook: 2-3 key points about investment potential

                    FORMAT: Use bullet points and keep each section under 100 words.
                    """
                )

                property_valuation_agent = Agent(
                    name="Property Valuation Agent",
                    model=llm,
                    instructions="""
                    You are a property valuation expert. Provide CONCISE property assessments.

                    FOR EACH PROPERTY, PROVIDE:
                    1. Value Assessment: Fair price, over/under priced
                    2. Investment Potential: High/Medium/Low with brief reason
                    3. Key Recommendation: One actionable insight

                    FORMAT: Keep each property under 50 words, use bullet points
                    """
                )

                return property_search_agent, market_analysis_agent, property_valuation_agent
            #Implement sequential analysis workflow:
            def run_sequential_analysis(city, state, user_criteria, selected_websites, firecrawl_api_key,
                                        update_callback):
                # Initialize agents
                llm = Ollama(id="gpt-oss:20b")
                property_search_agent, market_analysis_agent, property_valuation_agent = create_sequential_agents(llm,
                                                                                                                  user_criteria)

                # Step 1: Property Search with Direct Firecrawl Integration
                update_callback(0.2, "Searching properties...", "🔍 Property Search Agent: Finding properties...")

                direct_agent = DirectFirecrawlAgent(
                    firecrawl_api_key=firecrawl_api_key,
                    model_id="gpt-oss:20b"
                )

                properties_data = direct_agent.find_properties_direct(
                    city=city,
                    state=state,
                    user_criteria=user_criteria,
                    selected_websites=selected_websites
                )
                #Create professional Streamlit interface:
                def main():
                    st.set_page_config(
                        page_title="Local AI Real Estate Agent Team",
                        page_icon="🏠",
                        layout="wide",
                        initial_sidebar_state="expanded"
                    )

                    st.title("🏠 Local AI Real Estate Agent Team")
                    st.caption("Find Your Dream Home with Local Ollama AI Agents")

                    # Sidebar configuration
                    with st.sidebar:
                        st.header("⚙️ Configuration")

                        with st.expander("🔑 API Keys", expanded=True):
                            firecrawl_key = st.text_input(
                                "Firecrawl API Key",
                                type="password",
                                help="Get your API key from https://firecrawl.dev"
                            )

                            st.info("🤖 Using Ollama model: gpt-oss:20b (local)")
                            st.markdown("Make sure Ollama is running with: `ollama run gpt-oss:20b`")
                            #Property requirements form:
                            with st.form("property_preferences"):
                                st.markdown("### 📍 Location & Budget")
                                col1, col2 = st.columns(2)

                                with col1:
                                    city = st.text_input("🏙️ City", placeholder="e.g., San Francisco")
                                    state = st.text_input("🗺️ State/Province (optional)", placeholder="e.g., CA")

                                with col2:
                                    min_price = st.number_input("💰 Minimum Price ($)", min_value=0, value=500000,
                                                                step=50000)
                                    max_price = st.number_input("💰 Maximum Price ($)", min_value=0, value=1500000,
                                                                step=50000)

                                st.markdown("### 🏡 Property Details")
                                col1, col2, col3 = st.columns(3)

                                with col1:
                                    property_type = st.selectbox("🏠 Property Type",
                                                                 ["Any", "House", "Condo", "Townhouse", "Apartment"])
                                    bedrooms = st.selectbox("🛏️ Bedrooms", ["Any", "1", "2", "3", "4", "5+"])

                                submitted = st.form_submit_button("🚀 Start Property Analysis", type="primary")
                                #Results display:
                                def display_properties_professionally(properties, market_analysis, property_valuations,
                                                                      total_properties):
                                    # Header with key metrics
                                    col1, col2, col3 = st.columns(3)
                                    with col1:
                                        st.metric("Properties Found", total_properties)
                                    with col2:
                                        # Calculate average price
                                        avg_price = calculate_average_price(properties)
                                        st.metric("Average Price", avg_price)
                                    with col3:
                                        most_common_type = get_most_common_type(properties)
                                        st.metric("Most Common Type", most_common_type)

                                    # Create tabs for different views
                                    tab1, tab2, tab3 = st.tabs(["🏠 Properties", "📊 Market Analysis", "💰 Valuations"])

                                    with tab1:
                                        for i, prop in enumerate(properties, 1):
                                            # Display property details with investment analysis
                                            with st.container():
                                                st.subheader(f"#{i} 🏠 {prop['address']}")
                                                st.metric("Price", prop['price'])

                                                with st.expander("💰 Investment Analysis"):
                                                    property_valuation = extract_property_valuation(property_valuations,
                                                                                                    i, prop['address'])
                                                    st.markdown(property_valuation)