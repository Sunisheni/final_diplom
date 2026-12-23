from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BasketView,
    CategoryViewSet,
    ContactView,
    DetailsView,
    LoginView,
    OrderView,
    PartnerOrders,
    PartnerState,
    PartnerUpdate,
    PasswordResetConfirmView,
    PasswordResetView,
    ProductViewSet,
    RegisterConfirm,
    RegisterUser,
    ShopViewSet,
)

router = DefaultRouter()
# Контакты — под user/contact, как в Postman
router.register(r'user/contact', ContactView, basename='contact')
# Каталог
router.register(r'shops', ShopViewSet, basename='shops')
router.register(r'categories', CategoryViewSet, basename='categories')
router.register(r'products', ProductViewSet, basename='products')

urlpatterns = [
    path('user/register/', RegisterUser.as_view(), name='register'),
    path('user/register/confirm/', RegisterConfirm.as_view(), name='register_confirm'),
    path('user/login/', LoginView.as_view(), name='login'),
    path('user/details/', DetailsView.as_view(), name='details'),
    path('user/password_reset/', PasswordResetView.as_view(), name='password_reset'),
    path('user/password_reset/confirm/', PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('basket/', BasketView.as_view(), name='basket'),
    path('order/', OrderView.as_view(), name='order'),
    path('partner/update/', PartnerUpdate.as_view(), name='partner_update'),
    path('partner/state/', PartnerState.as_view(), name='partner_state'),
    path('partner/orders/', PartnerOrders.as_view(), name='partner_orders'),
    path('', include(router.urls)),
]