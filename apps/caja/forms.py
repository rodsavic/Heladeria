from django import forms

from apps.montos import MontoField

from .models import Caja, MovimientoCaja


class AbrirCajaForm(forms.Form):
    saldo_inicial = MontoField(label='Saldo inicial')
    observaciones = forms.CharField(
        label='Observaciones', required=False, max_length=Caja._meta.get_field('observaciones').max_length,
        widget=forms.TextInput(attrs={'class': 'form-control'}))


class MovimientoForm(forms.Form):
    monto = MontoField(label='Monto', permite_minimo=False)
    concepto = forms.CharField(
        label='Concepto', max_length=MovimientoCaja._meta.get_field('concepto').max_length,
        widget=forms.TextInput(attrs={'class': 'form-control'}))


class CerrarCajaForm(forms.Form):
    saldo_cierre = MontoField(label='Saldo contado')
