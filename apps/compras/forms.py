from django import forms

from apps.montos import MontoField
from apps.productos.models import Producto
from apps.proveedores.models import Proveedor

from .models import Compra


class ProveedorChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, proveedor):
        return f'{proveedor.nombre} ({proveedor.documento})'


class ProductoChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, producto):
        return producto.nombre


class CompraForm(forms.Form):
    proveedor = ProveedorChoiceField(
        label='Proveedor', queryset=Proveedor.objects.order_by('nombre'),
        widget=forms.Select(attrs={'class': 'form-select'}))
    nro_comprobante = forms.CharField(
        label='Nro. comprobante', required=False,
        max_length=Compra._meta.get_field('nro_comprobante').max_length,
        widget=forms.TextInput(attrs={'class': 'form-control'}))


class DetalleForm(forms.Form):
    producto = ProductoChoiceField(
        label='Producto', queryset=Producto.objects.order_by('nombre'),
        widget=forms.Select(attrs={'class': 'form-select'}))
    # No es un MontoField: aca '1.500' es uno y medio (ej. kilos), no mil quinientos.
    cantidad = forms.FloatField(
        label='Cantidad', min_value=0.001, initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}))
    total = MontoField(label='Total Gs.', permite_minimo=False)


# Las filas agregadas y dejadas en blanco se ignoran; tiene que quedar al menos una.
DetalleFormSet = forms.formset_factory(
    DetalleForm, extra=0, min_num=1, validate_min=True, max_num=200, validate_max=True)
