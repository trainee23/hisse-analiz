from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path('register/', views.register, name='register'),
    path("index/", views.index, name="index"),
    path("analiz/", views.analiz, name="analiz"),
    path("chart/", views.chart, name="chart"),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('page/', views.page, name='page'),
    path('update-user-status/', views.update_user_status, name='update_user_status'),
    path('upload/', views.upload_csv, name='upload'),
    path('export/csv/', views.export_csv, name='export_csv'),
    path('export/excel/', views.export_excel, name='export_excel'),

]
