import time
from datetime import datetime, timedelta
import numpy as np
from urllib import request
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.http import HttpResponse
from django.db import models
import json
import csv
import io
import re
from django.http import FileResponse
from openpyxl import Workbook
from .models import MadenlerData, HisselerData, Tbldenmee, UserStatus, UploadedFile
from django.apps import apps
from django.contrib.auth.models import User
from .models import UserStatus



def user_status_required(f):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not (request.user.is_superuser or request.user.is_staff):
            try:
                status = UserStatus.objects.get(user=request.user).status
                if status != 'approved':
                    messages.error(request, 'Hesabınız henüz yönetici tarafından onaylanmadı. Lütfen bekleyin.')
                    return redirect('login')
            except UserStatus.DoesNotExist:
                messages.error(request, 'Hesap durumunuz belirlenemedi. Yönetici ile iletişime geçin.')
                return redirect('login')
        return f(request, *args, **kwargs)
    return wrapper

def index(request):
    # Get selected table from dropdown (which is the file name)
    selected_table = request.GET.get('table_select', '')

    # Get all uploaded files
    uploaded_files = UploadedFile.objects.all().order_by('-uploaded_at')

    # Build dynamic tabs
    tables_data = []
    tables_to_show = []

    # Map file names to table types
    file_to_table_map = {}
    for uf in uploaded_files:
        # Detect table type from stored file
        header_sample = uf.file_name.lower()
        if 'hisseler' in header_sample or 'hacim' in header_sample:
            file_to_table_map[uf.file_name] = 'hisseler'
        elif 'tbldenmee' in header_sample or 'fiyat' in header_sample:
            file_to_table_map[uf.file_name] = 'tbldenmee'
        else:
            file_to_table_map[uf.file_name] = 'madenler'

    # Determine what to show
    if selected_table:
        # User selected a specific file
        tables_to_show = [selected_table]
    elif uploaded_files:
        # Show uploaded files
        for uf in uploaded_files:
            tables_to_show.append(uf.file_name)
    else:
        # Default tables
        tables_to_show = ['madenler', 'hisseler']

    # Map table names to models
    model_map = {
        'madenler': MadenlerData,
        'hisseler': HisselerData,
        'tbldenmee': Tbldenmee,
    }

# Get page size from GET parameter (default: 20)
    try:
        page_size = int(request.GET.get('page_size', 20))
        # Validate page_size - only allow specific values
        if page_size not in [10, 20, 50, 100]:
            page_size = 20
    except ValueError:
        page_size = 20

    for table_name in tables_to_show:
        # Determine which model to use
        if table_name in file_to_table_map:
            actual_table = file_to_table_map[table_name]
        elif table_name in model_map:
            actual_table = table_name
        else:
            # Try to detect from file name
            table_lower = table_name.lower()
            if 'hisseler' in table_lower or 'hacim' in table_lower:
                actual_table = 'hisseler'
            elif 'tbldenmee' in table_lower or 'fiyat' in table_lower:
                actual_table = 'tbldenmee'
            else:
                actual_table = 'madenler'

        model = model_map.get(actual_table)
        if model:
            try:
                data_list = model.objects.all().order_by('-id')
                paginator = Paginator(data_list, page_size)
                page_num = request.GET.get(f'{actual_table}_page', 1)
                try:
                    data = paginator.get_page(page_num)
                except:
                    data = paginator.get_page(1)

                tables_data.append({
                    'name': actual_table,
                    'display_name': table_name,
                    'data': data,
                    'total_count': paginator.count,
                    'total_pages': paginator.num_pages,
                    'page_size': page_size,
                })
            except Exception as e:
                print(f"Error loading {table_name}: {e}")

    # Get unique products for filter
    urun_list = list(
        set(MadenlerData.objects.values_list("urun", flat=True))
        | set(HisselerData.objects.values_list("urun", flat=True))
    )

    context = {
        "tables_data": tables_data,
        "uploaded_files": uploaded_files,
        "urun_list": urun_list,
        "selected_table": selected_table,
    }
    return render(request, "index.html", context)

# AJAX Load More endpoint
@user_status_required
def load_more_data(request):
    table_type = request.GET.get('table_type')
    page = request.GET.get('page', 1)

    try:
        page_num = int(page)
    except:
        page_num = 1

    if table_type == 'madenler':
        data_list = MadenlerData.objects.all().order_by('-id')
        paginator = Paginator(data_list, 20)
    elif table_type == 'hisseler':
        data_list = HisselerData.objects.all().order_by('-id')
        paginator = Paginator(data_list, 20)
    else:
        return JsonResponse({'error': 'Invalid table type'}, status=400)

    try:
        page_obj = paginator.get_page(page_num)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.get_page(paginator.num_pages)

    # Render partial template with just the rows
    rows_html = render(request, 'partials/table_rows.html', {
        'items': page_obj,
        'table_type': table_type,
    }).content.decode('utf-8')

    return JsonResponse({
        'success': True,
        'rows_html': rows_html,
        'current_page': page_obj.number,
        'has_next': page_obj.has_next(),
        'total_pages': paginator.num_pages,
        'total_count': paginator.count,
    })

def _fit_linear_ridge(X_train, y_train, alpha=0.0):
    n_samples, n_features = X_train.shape
    X_bias = np.hstack([np.ones((n_samples, 1), dtype=float), X_train])
    reg = np.eye(n_features + 1, dtype=float) * float(alpha)
    reg[0, 0] = 0.0
    a_mat = X_bias.T @ X_bias + reg + 1e-8 * np.eye(n_features + 1, dtype=float)
    b_vec = X_bias.T @ y_train
    return np.linalg.solve(a_mat, b_vec)


def _predict_linear_ridge(weights, X):
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(1, -1)
    X_bias = np.hstack([np.ones((X_arr.shape[0], 1), dtype=float), X_arr])
    return X_bias @ weights


def _predict_lag_knn(X_train, y_train, X_query, k=3):
    X_q = np.asarray(X_query, dtype=float)
    if X_q.ndim == 1:
        X_q = X_q.reshape(1, -1)
    preds = []
    k_eff = max(1, min(int(k), len(X_train)))
    for row in X_q:
        dists = np.linalg.norm(X_train - row, axis=1) + 1e-6
        idx = np.argsort(dists)[:k_eff]
        weights = 1.0 / dists[idx]
        weights /= np.sum(weights)
        preds.append(float(np.dot(weights, y_train[idx])))
    return np.array(preds, dtype=float)


def _fit_decision_tree(X, y, depth=0, max_depth=3, min_samples_split=4):
    if depth >= max_depth or len(y) < min_samples_split:
        return {"leaf": float(np.mean(y))}

    best_feat = None
    best_thresh = None
    best_sse = float("inf")
    _, n_features = X.shape

    for feat in range(n_features):
        vals = np.unique(X[:, feat])
        if len(vals) <= 1:
            continue
        thresholds = (vals[:-1] + vals[1:]) / 2.0
        for thresh in thresholds:
            left_mask = X[:, feat] <= thresh
            right_mask = ~left_mask
            if np.sum(left_mask) < 1 or np.sum(right_mask) < 1:
                continue
            y_left, y_right = y[left_mask], y[right_mask]
            sse_left = float(np.sum((y_left - np.mean(y_left)) ** 2))
            sse_right = float(np.sum((y_right - np.mean(y_right)) ** 2))
            total_sse = sse_left + sse_right
            if total_sse < best_sse:
                best_sse = total_sse
                best_feat = feat
                best_thresh = float(thresh)

    if best_feat is None:
        return {"leaf": float(np.mean(y))}

    left_mask = X[:, best_feat] <= best_thresh
    right_mask = ~left_mask
    return {
        "feat": best_feat,
        "thresh": best_thresh,
        "left": _fit_decision_tree(X[left_mask], y[left_mask], depth + 1, max_depth, min_samples_split),
        "right": _fit_decision_tree(X[right_mask], y[right_mask], depth + 1, max_depth, min_samples_split),
    }


def _predict_single_tree(node, row):
    if "leaf" in node:
        return node["leaf"]
    if row[node["feat"]] <= node["thresh"]:
        return _predict_single_tree(node["left"], row)
    return _predict_single_tree(node["right"], row)


def _predict_decision_tree(tree, X):
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(1, -1)
    return np.array([_predict_single_tree(tree, row) for row in X_arr], dtype=float)


def _fit_random_forest(X_train, y_train, n_estimators=15, max_depth=3, seed=42):
    rng = np.random.default_rng(seed)
    trees = []
    n_samples = len(X_train)
    for _ in range(n_estimators):
        sample_idx = rng.integers(0, n_samples, size=n_samples)
        tree = _fit_decision_tree(
            X_train[sample_idx],
            y_train[sample_idx],
            depth=0,
            max_depth=max_depth,
            min_samples_split=3,
        )
        trees.append(tree)
    return trees


def _predict_random_forest(trees, X):
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(1, -1)
    all_preds = np.array([_predict_decision_tree(t, X_arr) for t in trees], dtype=float)
    return np.mean(all_preds, axis=0)


def _calc_metrics(y_true, y_pred):
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    if len(y_true) > 1:
        ss_res = float(np.sum((y_true - y_pred) ** 2))
        ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
        r2 = float(1.0 - (ss_res / ss_tot)) if ss_tot > 1e-12 else 0.0
    else:
        r2 = 0.0
    return rmse, r2


def train_and_predict(values, forecast_days=7, window=3):
    start_time = time.time()
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]

    if len(arr) <= window + 2:
        last_val = float(arr[-1]) if len(arr) > 0 else 0.0
        return {
            "best_model": "Yetersiz Veri",
            "rmse": 0.0,
            "r2": 0.0,
            "accuracy_pct": 0.0,
            "elapsed": round(time.time() - start_time, 2),
            "predictions": [round(last_val, 2)] * forecast_days,
        }

    X, y = [], []
    for i in range(window, len(arr)):
        X.append(arr[i - window:i])
        y.append(arr[i])
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)

    split_idx = max(1, min(len(X) - 1, int(len(X) * 0.8)))
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    w_lin = _fit_linear_ridge(X_train, y_train, alpha=0.0)
    w_ridge = _fit_linear_ridge(X_train, y_train, alpha=1.0)
    tree_model = _fit_decision_tree(X_train, y_train, max_depth=3, min_samples_split=3)
    forest_model = _fit_random_forest(X_train, y_train, n_estimators=15, max_depth=3, seed=42)

    eval_X = X_test if len(X_test) > 0 else X_train
    eval_y = y_test if len(y_test) > 0 else y_train

    model_candidates = [
        ("Linear Regression", "linear", w_lin, _predict_linear_ridge(w_lin, eval_X)),
        ("Ridge", "ridge", w_ridge, _predict_linear_ridge(w_ridge, eval_X)),
        ("Lag KNN", "knn", None, _predict_lag_knn(X_train, y_train, eval_X, k=3)),
        ("Decision Tree", "tree", tree_model, _predict_decision_tree(tree_model, eval_X)),
        ("Random Forest", "forest", forest_model, _predict_random_forest(forest_model, eval_X)),
    ]

    best_name = None
    best_kind = None
    best_state = None
    best_rmse = float("inf")
    best_r2 = 0.0

    for name, kind, state, preds_eval in model_candidates:
        rmse, r2 = _calc_metrics(eval_y, preds_eval)
        if rmse < best_rmse:
            best_rmse = rmse
            best_r2 = r2
            best_name = name
            best_kind = kind
            best_state = state

    current_window = list(arr[-window:])
    future_preds = []
    for _ in range(max(1, int(forecast_days))):
        inp = np.asarray(current_window[-window:], dtype=float).reshape(1, -1)
        if best_kind == "knn":
            next_val = float(_predict_lag_knn(X, y, inp, k=3)[0])
        elif best_kind == "tree":
            next_val = float(_predict_decision_tree(best_state, inp)[0])
        elif best_kind == "forest":
            next_val = float(_predict_random_forest(best_state, inp)[0])
        else:
            next_val = float(_predict_linear_ridge(best_state, inp)[0])
        future_preds.append(round(next_val, 2))
        current_window.append(next_val)

    mean_price = float(np.mean(np.abs(y))) if len(y) > 0 else 1.0
    rel_acc = max(0.0, min(100.0, (1.0 - (best_rmse / max(mean_price, 1e-6))) * 100.0))

    return {
        "best_model": best_name,
        "rmse": round(best_rmse, 2),
        "r2": round(best_r2, 2),
        "accuracy_pct": round(rel_acc, 1),
        "elapsed": round(time.time() - start_time, 2),
        "predictions": future_preds,
    }

@user_status_required
def analiz(request):
    table_type = request.GET.get('table', 'hisseler')
    selected_urun = request.GET.get('urun', '')
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    try:
        forecast_days = int(request.GET.get('days', 7))
        if forecast_days < 1 or forecast_days > 60:
            forecast_days = 7
    except ValueError:
        forecast_days = 7

    # Get unique urun values for dropdown (for both tables)
    urun_list = []
    if table_type == 'hisseler':
        urun_list = list(HisselerData.objects.values_list('urun', flat=True).distinct().order_by('urun'))
    elif table_type == 'madenler':
        urun_list = list(MadenlerData.objects.values_list('urun', flat=True).distinct().order_by('urun'))
    urun_list = [u for u in urun_list if u]

    prediction_data = []

    if table_type == 'hisseler':
        qs = HisselerData.objects.all()
        if selected_urun:
            qs = qs.filter(urun=selected_urun)
        if start_date_str:
            try:
                d_start = datetime.strptime(start_date_str, '%Y-%m-%d').date()
                qs = qs.filter(tarih__gte=d_start)
            except ValueError:
                pass
        if end_date_str:
            try:
                d_end = datetime.strptime(end_date_str, '%Y-%m-%d').date()
                qs = qs.filter(tarih__lte=d_end)
            except ValueError:
                pass

        data_list = qs.order_by('-id')[:60]
        for item in data_list:
            prediction_data.append({
                'tarih': str(item.tarih) if item.tarih else '',
                'simdi': float(item.simdi) if item.simdi else 0,
                'acilis': float(item.acilis) if item.acilis else 0,
                'yuksek': float(item.yuksek) if item.yuksek else 0,
                'dusuk': float(item.dusuk) if item.dusuk else 0,
            })

    elif table_type == 'madenler':
        qs = MadenlerData.objects.all()
        if selected_urun:
            qs = qs.filter(urun__icontains=selected_urun)
        data_list = qs.order_by('-id')[:60]
        for item in data_list:
            prediction_data.append({
                'tarih': str(item.urun) if item.urun else '',
                'simdi': float(item.simdi) if item.simdi else 0,
                'acilis': float(item.acilis) if item.acilis else 0,
                'yuksek': float(item.yuksek) if item.yuksek else 0,
                'dusuk': float(item.dusuk) if item.dusuk else 0,
            })

    # Reverse to get chronological order for training and prediction
    prediction_data.reverse()

    values = [row['simdi'] for row in prediction_data if row['simdi'] is not None]
    ml_result = train_and_predict(values, forecast_days=forecast_days, window=3)

    # Gelecek gün tarihlerini üret (son kayıt tarihi parse edilebilirse onun üzerine ekle)
    last_date_str = prediction_data[-1]['tarih'] if prediction_data else ''
    base_date = None
    for fmt in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            base_date = datetime.strptime(last_date_str[:10], fmt).date()
            break
        except ValueError:
            pass
    if base_date is None:
        base_date = datetime.now().date()

    future_predictions = []
    prev_val = values[-1] if values else 0.0
    for i, pred_val in enumerate(ml_result['predictions'], start=1):
        next_dt = (base_date + timedelta(days=i)).strftime('%d.%m.%Y')
        diff_val = round(pred_val - prev_val, 2)
        future_predictions.append({
            'tarih': next_dt,
            'tahmin': pred_val,
            'fark': diff_val,
        })
        prev_val = pred_val
    default_end_date = datetime.now().strftime('%Y-%m-%d')
    default_start_date = (datetime.now() - timedelta(days=60)).strftime('%Y-%m-%d')
    context = {
        'table_type': table_type,
        'prediction_data_json': json.dumps(prediction_data),
        'urun_list': urun_list,
        'selected_urun': selected_urun,
        'start_date': start_date_str,
        'end_date': end_date_str,
        'forecast_days': forecast_days,
        'best_model': ml_result['best_model'],
        'rmse_score': ml_result['rmse'],
        'r2_score': ml_result['r2'],
        'accuracy_pct': ml_result['accuracy_pct'],
        'elapsed_sec': ml_result['elapsed'],
        'future_predictions': future_predictions,
        'future_predictions_json': json.dumps(future_predictions),
        'default_start_date': default_start_date,
        'default_end_date': default_end_date,
    }
    return render(request, "analiz.html", context)

@user_status_required
def chart(request):
    table_type = request.GET.get('table', 'hisseler')

    # Fetch data based on selected table
    chart_data = []

    if table_type == 'hisseler':
        data_list = HisselerData.objects.all().order_by('-id')[:100]
        for item in data_list:
            chart_data.append({
                'tarih': str(item.tarih) if item.tarih else '',
                'simdi': float(item.simdi) if item.simdi else 0,
                'acilis': float(item.acilis) if item.acilis else 0,
                'yuksek': float(item.yuksek) if item.yuksek else 0,
                'dusuk': float(item.dusuk) if item.dusuk else 0,
                'hac': float(item.hac) if item.hac else 0,
                'fark': float(item.fark) if item.fark else 0,
            })
    elif table_type == 'madenler':
        data_list = MadenlerData.objects.all().order_by('-id')[:100]
        for item in data_list:
            chart_data.append({
                'tarih': str(item.urun) if item.urun else '',
                'simdi': float(item.simdi) if item.simdi else 0,
                'acilis': float(item.acilis) if item.acilis else 0,
                'yuksek': float(item.yuksek) if item.yuksek else 0,
                'dusuk': float(item.dusuk) if item.dusuk else 0,
                'fark': str(item.fark) if item.fark else '',
            })
    elif table_type == 'tbldenmee':
        data_list = Tbldenmee.objects.all().order_by('-id')[:100]
        for item in data_list:
            chart_data.append({
                'tarih': str(item.tarih) if item.tarih else '',
                'fiyat': float(item.fiyat) if item.fiyat else 0,
                'degisim': float(item.degisim) if item.degisim else 0,
            })

    context = {
        'table_type': table_type,
        'chart_data_json': json.dumps(chart_data),
    }
    return render(request, "chart.html", context)

# Authentication views
@csrf_protect
def register(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        password_confirm = request.POST['password_confirm']

        if password != password_confirm:
            messages.error(request, 'Passwords do not match!')
            return render(request, "register.html")

        if len(password) < 6:
            messages.error(request, 'Password must be at least 6 characters!')
            return render(request, "register.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists!')
            return render(request, "register.html")

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already exists!')
            return render(request, "register.html")

        try:
            user = User.objects.create_user(username=username, email=email, password=password)
            # Create UserStatus with 'pending' status
            UserStatus.objects.create(user=user, status='pending')
            messages.success(request, 'Kaydınız alınmıştır! Yönetici onayı bekleniyor.')
            # After registration, logout and redirect to login
            logout(request)
            return redirect('login')
        except Exception as e:
            messages.error(request, 'Registration failed. Please try again.')

    return render(request, "register.html")

@csrf_protect
def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        print(f"🔍 Trying to login with email: '{email}'")

        # Try email authentication first
        user = authenticate(request, username=email, password=password)

        # If email fails, try username (email prefix)
        if user is None:
            username = email.split('@')[0]
            user = authenticate(request, username=username, password=password)

        if user is not None:
            print(f"✅ USER AUTHENTICATED: {user.username}")

            # Fallback status check (backend should handle, but double-check)
            from .models import UserStatus
            try:
                user_status = UserStatus.objects.get(user=user)
                if user_status.status != 'approved' and not (user.is_superuser or user.is_staff):
                    print(f"❌ PENDING/REJECTED: {user_status.status}")
                    messages.error(request, 'Hesabınız henüz yönetici tarafından onaylanmadı. Lütfen bekleyin.')
                    return render(request, 'login.html')
            except UserStatus.DoesNotExist:
                print("❌ NO STATUS")
                messages.error(request, 'Hesap durumunuz belirlenemedi. Yönetici ile iletişime geçin.')
                return render(request, 'login.html')

            print(f"✅ LOGIN FINAL SUCCESS: {user.username}")
            login(request, user)

            # Role-based redirection
            if user.is_superuser or user.is_staff:
                print("🔄 Redirecting to dashboard")
                return redirect('dashboard')
            else:
                print("🔄 Redirecting to index")
                return redirect('index')
        else:
            print("❌ LOGIN FAILED")
            messages.error(request, 'E-posta veya şifre hatalı!')

    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully!')
    return redirect('login')

# Protected views
@login_required
def dashboard(request):
    # Get all users with their status
    users_list = []

    # Get all users
    all_users = User.objects.all().order_by('-date_joined')

    for user in all_users:
        # Get or create user status
        user_status, created = UserStatus.objects.get_or_create(
            user=user,
            defaults={'status': 'pending', 'registration_date': user.date_joined}
        )

        users_list.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'date_joined': user.date_joined.strftime('%d %b %Y, %H:%M') if user.date_joined else '',
            'status': user_status.status,
            'registration_date': user_status.registration_date.strftime('%d %b %Y, %H:%M') if user_status.registration_date else '',
        })

    # Calculate counts
    pending_count = sum(1 for u in users_list if u['status'] == 'pending')
    approved_count = sum(1 for u in users_list if u['status'] == 'approved')
    rejected_count = sum(1 for u in users_list if u['status'] == 'rejected')

    context = {
        'users_list': users_list,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
    }
    return render(request, "dashboard.html", context)

@login_required
def update_user_status(request):
    """AJAX endpoint to approve/reject users"""
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        new_status = request.POST.get('status')

        try:
            user = User.objects.get(id=user_id)
            user_status, created = UserStatus.objects.get_or_create(
                user=user,
                defaults={'status': new_status}
            )
            user_status.status = new_status
            user_status.save()

            return JsonResponse({
                'success': True,
                'message': f'User {user.username} status updated to {new_status}'
            })
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'User not found'}, status=404)

    return JsonResponse({'error': 'Invalid request'}, status=400)

@user_status_required
def page(request):
    if request.method == 'POST':
        # Add new data to tbldenmee
        try:
            fiyat = request.POST.get('fiyat')
            degisim = request.POST.get('degisim')
            tarih = request.POST.get('tarih')

            new_entry = Tbldenmee(
                fiyat=fiyat,
                degisim=degisim,
                tarih=tarih
            )
            new_entry.save()
            messages.success(request, 'Veri başarıyla eklendi!')
        except Exception as e:
            messages.error(request, f'Vei eklenirken hata oluştu: {e}')

        return redirect('page')

    # Query tbldenmee data and pass to template
    tbldenmee_data = Tbldenmee.objects.all().order_by('-id')
    context = {
        'tbldenmee': tbldenmee_data
    }
    return render(request, "page.html", context)

def sanitize_table_name(name):
    """Convert filename to valid table name"""
    # Remove extension
    name = name.rsplit('.', 1)[0]
    # Replace non-alphanumeric with underscore
    name = re.sub(r'[^a-zA-Z0-9]', '_', name)
    # Remove consecutive underscores
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing underscores
    name = name.strip('_')
    return name.lower() if name else 'uploaded_data'

def create_dynamic_model(table_name, columns):
    """Create a dynamic Django model for the table"""
    attrs = {'__module__': 'analiz.models'}

    # Add columns as fields
    for col in columns:
        field_name = sanitize_table_name(col)
        attrs[field_name] = models.CharField(max_length=255, null=True, blank=True)

    # Add Meta class
    class Meta:
        db_table = table_name
        managed = True

    attrs['Meta'] = Meta

    return type(table_name, (models.Model,), attrs)
 
     

@user_status_required
def upload_csv(request):
    """Handle CSV file upload and insert data into database"""
    def normalize_tr(text):
        tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
        return str(text or "").translate(tr_map).lower().strip()

    if request.method == 'POST':
        csv_file = request.FILES.get('file')
        if not csv_file:
            messages.error(request, 'Lütfen bir CSV dosyası seçin!')
            return redirect('index')

        # Check file extension
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Sadece CSV dosyaları kabul edilir!')
            return redirect('index')

        try:
            # Read CSV file - try multiple encodings
            csv_data = csv_file.read()
            encodings_to_try = ['utf-8', 'utf-8-sig', 'cp1254', 'windows-1254', 'iso-8859-9', 'latin-1']
            decoded_data = None

            for encoding in encodings_to_try:
                try:
                    decoded_data = csv_data.decode(encoding)
                    break
                except Exception:
                    continue

            if not decoded_data:
                decoded_data = csv_data.decode('utf-8', errors='replace')

            reader = csv.reader(io.StringIO(decoded_data))

            # Get header row (column names)
            header = next(reader)
            header_norm = [normalize_tr(h) for h in header]

            hasTarih = any('tarih' in h for h in header_norm)
            hasHacim = any('hacim' in h or 'hac' in h for h in header_norm)
            hasFiyat = any('fiyat' in h for h in header_norm)
            hasDegisim = any('degisim' in h for h in header_norm)
            hasSimdi = any('simdi' in h for h in header_norm)
            hasAcilis = any('acilis' in h for h in header_norm)
            hasUrun = any('urun' in h for h in header_norm)

            # Determine table type
            if hasHacim or (hasTarih and not hasFiyat):
                table_name = 'hisseler'
            elif hasFiyat and hasDegisim and not hasSimdi:
                table_name = 'tbldenmee'
            elif hasUrun or (hasSimdi and hasAcilis):
                table_name = 'madenler'
            else:
                table_name = 'madenler'

            # Get model class
            model_map = {
                'madenler': MadenlerData,
                'hisseler': HisselerData,
                'tbldenmee': Tbldenmee,
            }

            model_class = model_map.get(table_name, MadenlerData)

            def parse_num_val(val):
                if val is None:
                    return None
                s = str(val).strip()
                if not s:
                    return None
                if ',' in s and '.' in s:
                    s = s.replace('.', '').replace(',', '.')
                elif ',' in s:
                    s = s.replace(',', '.')
                try:
                    return float(s)
                except ValueError:
                    return None

            # Insert data
            rows_created = 0
            for row in reader:
                if not row:
                    continue
                try:
                    # Handle hisseler table
                    if table_name == 'hisseler' and len(row) >= 8:
                        has_id_col = len(header_norm) > 0 and header_norm[0] == 'id'
                        offset = 1 if has_id_col else 0

                        urun_val = row[offset].strip() if len(row) > offset and row[offset] else None
                        tarih_raw = row[offset + 1].strip() if len(row) > offset + 1 and row[offset + 1] else ''

                        tarih_val = None
                        if tarih_raw:
                            for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y', '%b. %d, %Y', '%B %d, %Y'):
                                try:
                                    tarih_val = datetime.strptime(tarih_raw, fmt).date()
                                    break
                                except ValueError:
                                    pass

                        model_class.objects.update_or_create(
                            urun=urun_val,
                            tarih=tarih_val,
                            defaults={
                                'simdi': parse_num_val(row[offset + 2] if len(row) > offset + 2 else None),
                                'acilis': parse_num_val(row[offset + 3] if len(row) > offset + 3 else None),
                                'yuksek': parse_num_val(row[offset + 4] if len(row) > offset + 4 else None),
                                'dusuk': parse_num_val(row[offset + 5] if len(row) > offset + 5 else None),
                                'hac': parse_num_val(row[offset + 6] if len(row) > offset + 6 else None),
                                'fark': parse_num_val(row[offset + 7] if len(row) > offset + 7 else None),
                            }
                        )
                        rows_created += 1

                    # Handle madenler table
                    elif table_name == 'madenler' and len(row) >= 2:
                        has_id_col = len(header_norm) > 0 and header_norm[0] == 'id'
                        offset = 1 if has_id_col else 0

                        urun_val = row[offset].strip() if len(row) > offset and row[offset] else None
                        fark_val = row[offset + 5].strip() if len(row) > offset + 5 and row[offset + 5] else None

                        if urun_val:
                            madenler = MadenlerData(
                                urun=urun_val,
                                simdi=parse_num_val(row[offset + 1] if len(row) > offset + 1 else None),
                                acilis=parse_num_val(row[offset + 2] if len(row) > offset + 2 else None),
                                yuksek=parse_num_val(row[offset + 3] if len(row) > offset + 3 else None),
                                dusuk=parse_num_val(row[offset + 4] if len(row) > offset + 4 else None),
                                fark=fark_val,
                            )
                            madenler.save()
                            rows_created += 1

                    # Handle tbldenmee table
                    elif table_name == 'tbldenmee' and len(row) >= 2:
                        has_id_col = len(header_norm) > 0 and header_norm[0] == 'id'
                        offset = 1 if has_id_col else 0

                        tarih_raw = row[offset].strip() if len(row) > offset and row[offset] else ''
                        tarih_val = None
                        if tarih_raw:
                            for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y', '%b. %d, %Y', '%B %d, %Y'):
                                try:
                                    tarih_val = datetime.strptime(tarih_raw, fmt).date()
                                    break
                                except ValueError:
                                    pass

                        kayit = model_class(
                            tarih=tarih_val,
                            fiyat=parse_num_val(row[offset + 1] if len(row) > offset + 1 else None),
                            degisim=parse_num_val(row[offset + 2] if len(row) > offset + 2 else None),
                        )
                        kayit.save()
                        rows_created += 1

                except Exception as e:
                    print(f"Error processing row {rows_created + 1}: {row} - {e}")
                    continue

            # Track uploaded file
            if rows_created > 0:
                UploadedFile.objects.update_or_create(
                    table_name=csv_file.name,
                    defaults={
                        'file_name': csv_file.name,
                        'row_count': rows_created,
                    }
                )
                messages.success(request, f'{rows_created} satır "{table_name}" tablosuna eklendi!')
            else:
                messages.warning(request, 'Hiç veri yüklenemedi! Tablo yapısı tanınamadı.')

            return redirect('index')

        except Exception as e:
            messages.error(request, f'CSV dosyası işlenirken hata oluştu: {e}')
            return redirect('index')

    return redirect('index')

# Export functions
@user_status_required
def export_csv(request):
    """Export data as CSV"""
    table_type = request.GET.get('table', 'madenler')

    model_map = {
        'madenler': MadenlerData,
        'hisseler': HisselerData,
        'tbldenmee': Tbldenmee,
    }

    model = model_map.get(table_type, MadenlerData)
    data_list = model.objects.all().order_by('-id')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{table_type}_export.csv"'

    writer = csv.writer(response)
    if table_type == 'madenler':
        writer.writerow(['ID', 'Ürün', 'Şimdi', 'Açılış', 'Yüksek', 'Düşük', 'Fark'])
        for item in data_list:
            writer.writerow([item.id, item.urun, item.simdi, item.acilis, item.yuksek, item.dusuk, item.fark])
    elif table_type == 'hisseler':
        writer.writerow(['ID', 'Ürün', 'Tarih', 'Şimdi', 'Açılış', 'Yüksek', 'Düşük', 'Hacim', 'Fark'])
        for item in data_list:
            writer.writerow([item.id, item.urun, item.tarih, item.simdi, item.acilis, item.yuksek, item.dusuk, item.hac, item.fark])
    elif table_type == 'tbldenmee':
        writer.writerow(['ID', 'Fiyat', 'Değişim', 'Tarih'])
        for item in data_list:
            writer.writerow([item.id, item.fiyat, item.degisim, item.tarih])

    return response

@login_required
def export_excel(request):
    """Export data as Excel"""
    table_type = request.GET.get('table', 'madenler')

    model_map = {
        'madenler': MadenlerData,
        'hisseler': HisselerData,
        'tbldenmee': Tbldenmee,
    }

    model = model_map.get(table_type, MadenlerData)
    data_list = model.objects.all().order_by('-id')

    wb = Workbook()
    ws = wb.active
    ws.title = table_type.title()

    if table_type == 'madenler':
        headers = ['ID', 'Ürün', 'Şimdi', 'Açılış', 'Yüksek', 'Düşük', 'Fark']
        for item in data_list:
            ws.append([item.id, item.urun, item.simdi, item.acilis, item.yuksek, item.dusuk, item.fark])
    elif table_type == 'hisseler':
        headers = ['ID', 'Ürün', 'Tarih', 'Şimdi', 'Açılış', 'Yüksek', 'Düşük', 'Hacim', 'Fark']
        for item in data_list:
            ws.append([item.id, item.urun, item.tarih, item.simdi, item.acilis, item.yuksek, item.dusuk, item.hac, item.fark])
    elif table_type == 'tbldenmee':
        headers = ['ID', 'Fiyat', 'Değişim', 'Tarih']
        for item in data_list:
            ws.append([item.id, item.fiyat, item.degisim, item.tarih])
    else:
        headers = ['ID', 'Data']

    ws.append(headers)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{table_type}_export.xlsx"'

    return response
