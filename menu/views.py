from django.shortcuts import render, get_object_or_404
from .models import Category, MenuItem

def home(request):
    categories = Category.objects.all()
    featured_items = MenuItem.objects.filter(is_available=True)[:8]  # увеличил до 8
    return render(request, 'home.html', {
        'categories': categories,
        'featured_items': featured_items
    })

def menu_list(request):
    categories = Category.objects.prefetch_related('items').all()
    return render(request, 'menu.html', {'categories': categories})

def category_detail(request, pk):
    category = get_object_or_404(Category, pk=pk)
    items = category.items.filter(is_available=True)
    return render(request, 'category_detail.html', {
        'category': category,
        'items': items
    })