from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from menu.models import MenuItem
from .models import Order, OrderItem
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login


def cart(request):
    cart = request.session.get('cart', {})
    items = []
    total = 0
    
    for item_id, quantity in cart.items():
        menu_item = get_object_or_404(MenuItem, id=item_id)
        subtotal = menu_item.price * quantity
        total += subtotal
        items.append({
            'item': menu_item,
            'quantity': quantity,
            'subtotal': subtotal
        })
    
    return render(request, 'cart.html', {
        'items': items,
        'total': total
    })


def add_to_cart(request, item_id):
    menu_item = get_object_or_404(MenuItem, id=item_id)
    cart = request.session.get('cart', {})
    cart[str(item_id)] = cart.get(str(item_id), 0) + 1
    request.session['cart'] = cart
    messages.success(request, f'{menu_item.name} добавлен в корзину!')
    return redirect('cart')


@login_required
def create_order(request):
    if request.method == 'POST':
        print("=== POST запрос получен ===")  # Для отладки
        print(request.POST)
        
        cart_data = request.session.get('cart', {})
        if not cart_data:
            messages.error(request, 'Корзина пуста!')
            return redirect('cart')
        
        address = request.POST.get('address')
        phone = request.POST.get('phone')
        payment_method = request.POST.get('payment_method')
        
        print(f"Address: {address}, Phone: {phone}, Payment: {payment_method}")
        
        if not address or not phone or not payment_method:
            messages.error(request, 'Заполните все обязательные поля!')
            return redirect('cart')
        
        if payment_method == 'online':
            card_number = request.POST.get('card_number', '').strip()
            if not card_number:
                messages.error(request, 'Введите номер карты!')
                return redirect('cart')
        
        try:
            order = Order.objects.create(
                user=request.user,
                address=address,
                phone=phone,
                payment_method=payment_method,
                total_price=0
            )
            
            total = 0
            for item_id, quantity in cart_data.items():
                menu_item = get_object_or_404(MenuItem, id=item_id)
                subtotal = menu_item.price * quantity
                total += subtotal
                OrderItem.objects.create(
                    order=order,
                    menu_item=menu_item,
                    quantity=quantity,
                    price=menu_item.price
                )
            
            order.total_price = total
            order.save()
            
            request.session['cart'] = {}
            
            messages.success(request, f'✅ Заказ №{order.id} успешно оформлен!')
            return redirect('order_success', order_id=order.id)
            
        except Exception as e:
            print(f"Ошибка: {e}")
            messages.error(request, f'Ошибка при создании заказа: {e}')
            return redirect('cart')
    
    return redirect('cart')


def order_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'order_success.html', {'order': order})


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно!')
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Order
import json
import re
import google.generativeai as genai


@csrf_exempt
def ask_ai(request):

    if request.method != "POST":
        return JsonResponse({
            "reply": "Неверный метод запроса."
        })

    try:
        data = json.loads(request.body)
        user_message = data.get("message", "").strip()

        if not user_message:
            return JsonResponse({
                "reply": "Введите сообщение."
            })

        msg = user_message.lower()

        # =====================================================
        # Статусы заказов
        # =====================================================

        status_names = {
            'pending': 'В обработке',
            'confirmed': 'Подтверждён',
            'preparing': 'Готовится',
            'delivering': 'В доставке',
            'delivered': 'Доставлен',
            'cancelled': 'Отменён'
        }

        # =====================================================
        # Проверка заказа по номеру
        # =====================================================

        if "заказ" in msg:

            match = re.search(r"\d+", msg)

            if match:
                order_id = int(match.group())

                try:
                    order = Order.objects.get(id=order_id)

                    return JsonResponse({
                        "reply":
                        f"Заказ №{order.id}\n"
                        f"Статус: {status_names.get(order.status, order.status)}\n"
                        f"Сумма: {order.total_price} ₸"
                    })

                except Order.DoesNotExist:
                    return JsonResponse({
                        "reply": f"Заказ №{order_id} не найден."
                    })

        # =====================================================
        # Готовые ответы
        # =====================================================

        if any(word in msg for word in [
            "доставка",
            "сколько ждать",
            "время доставки"
        ]):
            return JsonResponse({
                "reply":
                "Среднее время доставки составляет от 30 до 60 минут."
            })

        if any(word in msg for word in [
            "оплата",
            "оплатить",
            "способ оплаты"
        ]):
            return JsonResponse({
                "reply":
                "Мы принимаем оплату наличными, банковской картой и онлайн."
            })

        if any(word in msg for word in [
            "отменить",
            "отмена заказа"
        ]):
            return JsonResponse({
                "reply":
                "Для отмены заказа свяжитесь с оператором или позвоните в службу поддержки."
            })

        if any(word in msg for word in [
            "телефон",
            "оператор",
            "поддержка"
        ]):
            return JsonResponse({
                "reply":
                "Телефон поддержки: +7 (777) 123-45-67"
            })

        if any(word in msg for word in [
            "привет",
            "здравствуйте",
            "добрый день"
        ]):
            return JsonResponse({
                "reply":
                "Здравствуйте! Чем могу помочь?"
            })

        # =====================================================
        # Если вопрос нестандартный → Gemini
        # =====================================================

        genai.configure(
            api_key=""
        )

        model = genai.GenerativeModel(
            "gemini-3.5-flash"
        )

        prompt = f"""
        Ты — официальный ИИ-помощник ресторана "Доставка Еды".
        Ты обязан знать актуальное меню и цены. Никогда не говори, что не знаешь цены.

        === АКТУАЛЬНОЕ МЕНЮ И ЦЕНЫ (используй ТОЛЬКО эти данные) ===

        Пицца:
        - Маргарита — 2790 ₸
        - Пепперони — 2890 ₸
        - Четыре сыра — 2990 ₸

        Суши и роллы:
        - Филадельфия — 2350 ₸
        - Калифорния — 2290 ₸
        - Нигири с лососем — 2390 ₸

        Фастфуд:
        - Донер с курицей — 1890 ₸
        - Шефбургер — 1790 ₸

        Напитки:
        - Кола 0.5л — 790 ₸
        - Спрайт 0.5л — 790 ₸

        ПРАВИЛА (обязательно соблюдай):
        - Всегда отвечай с использованием цен из списка выше.
        - Будь дружелюбным, энергичным и полезным.
        - Если вопрос про дешёвое блюдо — предлагай Шефбургер за 1790 ₸.
        - Никогда не говори "я не знаю цену" или "обращайтесь к оператору" по поводу меню.

        Вопрос пользователя: {user_message}

        Ответь:
        """

        response = model.generate_content(prompt)

        return JsonResponse({
            "reply": response.text
        })

    except Exception as e:
        return JsonResponse({
            "reply": f"Ошибка: {str(e)}"
        }, status=500)