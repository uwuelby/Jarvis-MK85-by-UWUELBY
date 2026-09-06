"""Passive-income starter kit for lightweight digital services and lead generation."""

from .bots_pack import AutoresponderBotHandler, LeadBotHandler, SalesBotHandler
from .offers import (
    OFFERS_DB,
    SERVICE_PACKAGES,
    generate_commercial_proposal,
    generate_offer,
    generate_lead_capture_message,
    package_recommendation,
)

__all__ = [
    "OFFERS_DB",
    "SERVICE_PACKAGES",
    "generate_commercial_proposal",
    "generate_offer",
    "generate_lead_capture_message",
    "package_recommendation",
    "LeadBotHandler",
    "SalesBotHandler",
    "AutoresponderBotHandler",
]
