from django.contrib import admin
from .models import *
# Register your models here.
class OrderIteminLine(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ["product"]
admin.site.register(OrderItem)

class OrderAdmin(admin.ModelAdmin):
    list_display = ["id","full_name","email","paid","created_at"]
    list_filter = ["paid"]
    inlines = [OrderIteminLine]
admin.site.register(Order,OrderAdmin)