from .views import RegisterUser, LoginView
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RegisterUser, LoginView, ContactView

# Создаем роутер и регистрируем наш ViewSet
router = DefaultRouter()
router.register(r'contacts', ContactView, basename='contacts')

urlpatterns = [
    path('register/', RegisterUser.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),

    # Маршруты ViewSet (контакты)
    path('', include(router.urls)),
]

