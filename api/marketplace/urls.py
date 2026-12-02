from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AcceptProposalView,
    CategoryListView,
    CurrentProfileView,
    ProviderSearchView,
    RegisterView,
    RequestProposalListCreateView,
    ServiceRequestListCreateView,
    VerifyCodeView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/verify/", VerifyCodeView.as_view(), name="auth-verify"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("profile/", CurrentProfileView.as_view(), name="profile"),
    path("categories/", CategoryListView.as_view(), name="categories"),
    path("providers/", ProviderSearchView.as_view(), name="providers"),
    path("requests/", ServiceRequestListCreateView.as_view(), name="requests"),
    path(
        "requests/<uuid:request_id>/proposals/",
        RequestProposalListCreateView.as_view(),
        name="request-proposals",
    ),
    path("proposals/<int:pk>/accept/", AcceptProposalView.as_view(), name="proposal-accept"),
]
