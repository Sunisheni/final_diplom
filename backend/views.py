from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import viewsets, permissions
from .models import Contact
from .serializers import ContactSerializer

from .serializers import UserSerializer,LoginSerializer


class RegisterUser(APIView):
    """Регистрация нового пользователя."""
    permission_classes = [AllowAny]

    def post(self,request):
        serializer = UserSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token, _ = Token.objects.get_or_create(user=user)
            return Response({'token':token.key}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    """Вход по email и паролю."""
    permission_classes = [AllowAny]

    def post(self,request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']

            #Ищем пользователя по email (так как username = email)
            user = authenticate(username=email, password=password)

            if user:
                token, _ = Token.objects.get_or_create(user=user)
                return Response({'token':token.key}, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContactView(viewsets.ModelViewSet):
    """
    API для управления контактами пользователя.
    Автоматически создает эндпоинты: GET, POST, PUT, DELETE.
    """
    serializer_class = ContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Пользователь видит только свои контакты
        return Contact.objects.filter(user=self.request.user)