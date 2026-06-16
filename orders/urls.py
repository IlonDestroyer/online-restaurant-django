from django.urls import path
from . import views

urlpatterns = [
    path('cart/', views.cart, name='cart'),
    path('add-to-cart/<int:item_id>/', views.add_to_cart, name='add_to_cart'),
    path('order/create/', views.create_order, name='create_order'),
    path('order/success/<int:order_id>/', views.order_success, name='order_success'),
    path('chat/', views.ask_ai, name='ask_ai'),   
]