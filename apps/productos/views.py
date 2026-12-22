import logging

from django.contrib.auth.decorators import login_required, permission_required
from django.db import IntegrityError, transaction
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render,redirect
from django.contrib import messages
from .forms import *
from django.core.paginator import Paginator

@login_required(login_url="/")
def productosReadView(request):
    query = request.GET.get('q')
    productos = Producto.objects.select_related('id_medida').all().order_by('nombre')

    if query:
        productos = productos.filter(nombre__icontains=query)

    columnas = ['Nombre','Precio Actual','Precio Pedidos Ya','Stock Minimo','Stock Actual','Vencimiento','Costo Actual','Medida']
    paginator = Paginator(productos,10)
    page_number = request.GET.get('page')
    items_page=paginator.get_page(page_number)
    context = {
        'columnas':columnas,
        'productos':productos,
        'items_page': items_page,
        'query': query
    }

    return render(request, 'productos/productos.html', context=context)

@login_required(login_url="/")
def createProductosView(request):
    if request.method == 'POST':
        form = ProductosForm(request.POST)
        if form.is_valid():
            try:
                nombre = request.POST['nombre']
                precio_actual = request.POST['precio_actual']
                precio_pedidos_ya_raw = request.POST.get('precio_pedidos_ya')
                precio_pedidos_ya = float(precio_pedidos_ya_raw) if precio_pedidos_ya_raw else 0
                if precio_pedidos_ya <= 0:
                    precio_pedidos_ya = float(precio_actual) * 1.30
                stock_minimo = request.POST['stock_minimo']
                stock_actual = request.POST['stock_actual']
                vencimiento = request.POST['vencimiento']
                costo_actual = request.POST['costo_actual']
                id_medida = Medida.objects.get(id_medida=request.POST['id_medida'])
                id_iva = Iva.objects.get(id_iva=request.POST['id_iva'])

                productoNuevo = Producto.objects.create(
                    nombre =nombre,
                    precio_actual = precio_actual,
                    precio_pedidos_ya=precio_pedidos_ya,
                    stock_minimo= stock_minimo,
                    stock_actual = stock_actual,
                    vencimiento = vencimiento,
                    costo_actual = costo_actual,
                    usuario_creacion = request.user.id,
                    id_iva = id_iva,
                    id_medida = id_medida
                )
                productoNuevo.save()
                messages.success(request, 'Producto creado exitosamente')
                return redirect('productos:productos')
            except Exception as e:
                error_message = str(e)  # Captura el mensaje de error
                messages.error(request, f'Error en el servidor: {error_message}')
                logging.error(f'Error al crear producto: {error_message}')  # O puedes registrar el error en un archivo de log
                return redirect('productos:productos')
        else:
            # Datos invalidos en el formulario, renderizamos de nuevo con los errores
            if 'nombre' in form.errors:
                messages.error(request, 'El nombre ya existe!',
                              extra_tags="Verificalo e intenta de nuevo.")
            return render(request, 'productos/crear_productos.html', {'form': form})
    else:
        form = ProductosForm()

    return render(request,'productos/crear_productos.html',{'form':form})


@login_required(login_url="/")
@permission_required("productos.change_producto", login_url="/")
def ProductoUpdateView(request, id_producto):
    """Vista para modificar producto"""
    producto = Producto.objects.get(id_producto=id_producto)
    # Si se desea guardar en la BDD
    if request.method == 'POST':
        # Creamos una instancia de formulario y la llenamos con el data del request:
        form = ProductosForm(request.POST, instance=producto)
        # Si no se han hecho modificaciones
        if not form.has_changed():
            messages.info(request, "No ha hecho ningun cambio", extra_tags=" ")
            return redirect('productos:productos')
        # Verificamos que los datos sean validos:
        if form.is_valid():
            form.save()
            messages.success(request, 'producto: ' +
                             request.POST['nombre'] + ' modificado exitosamente!', extra_tags=" ")
            return redirect('productos:productos')
        else:
            # Datos invalidos en el formulario, renderizamos de nuevo con los errores
            if 'nombre' in form.errors:
                messages.info(request, 'El nombre ya existe!',
                              extra_tags="Verifica e intenta de nuevo.")
            return render(request, 'productos/editar_producto.html',
                          {'form': form, 'producto': producto})
    else:
        # Si es una solicitud GET envia el template
        context = {
            'resaltar_boton': 'stock-productos',
            'form': ProductosForm(instance=producto),
            'producto': producto
        }
        return render(request, 'productos/editar_producto.html', context=context)

@login_required(login_url="/")
@permission_required("productos.delete_producto", login_url="/")
@require_POST
def productoDeleteView(request, id_producto):
    producto = get_object_or_404(Producto, pk=id_producto)
    try:
        with transaction.atomic():
            producto.delete()
    except IntegrityError:  # incluye ProtectedError
        messages.error(request, 'No se puede eliminar el producto porque tiene operaciones registradas.')
        return redirect('productos:productos')
    messages.success(request,"Producto eliminado correctamente")
    return redirect('productos:productos')


@login_required(login_url="/")
def productos_json(request):
    productos = list(
        Producto.objects.select_related("id_medida").order_by('nombre').values(
            "id_producto",
            "nombre",
            "precio_actual",
            "precio_pedidos_ya",
            "stock_minimo",
            "stock_actual",
            "vencimiento",
            "costo_actual",
            "id_medida__descripcion",
        )
    )
    return JsonResponse(productos, safe=False)
