"""Campo de formulario para montos en guaranies, con el mismo criterio que la app de escritorio."""
import re

from django import forms


def parsear_monto(texto):
    """'1.500', '1,500', '1500' y 'Gs. 1.500' valen 1500. Devuelve None si no es un monto."""
    limpio = re.sub(r'^\s*gs\.?', '', texto, flags=re.IGNORECASE)
    limpio = re.sub(r'\s', '', limpio)
    if re.fullmatch(r'-?[0-9]{1,3}(\.[0-9]{3})+(,[0-9]+)?', limpio):
        limpio = limpio.replace('.', '').replace(',', '.')
    elif re.fullmatch(r'-?[0-9]{1,3}(,[0-9]{3})+(\.[0-9]+)?', limpio):
        limpio = limpio.replace(',', '')
    elif re.fullmatch(r'-?[0-9]+([.,][0-9]+)?', limpio):
        limpio = limpio.replace(',', '.')
    else:
        return None
    return float(limpio)


def monto_editable(valor):
    """Texto para precargar un MontoField."""
    return f'{valor:,.0f}'.replace(',', '.')


class MontoField(forms.CharField):
    def __init__(self, *, minimo=0, permite_minimo=True, **kwargs):
        self.minimo = minimo
        self.permite_minimo = permite_minimo
        kwargs.setdefault('max_length', 20)
        kwargs.setdefault('widget', forms.TextInput(attrs={'class': 'form-control', 'inputmode': 'decimal', 'autocomplete': 'off'}))
        super().__init__(**kwargs)

    def clean(self, value):
        texto = super().clean(value)
        if not texto:
            return None
        monto = parsear_monto(texto)
        if monto is None:
            raise forms.ValidationError('Ingresá un monto válido.')
        if monto < self.minimo or (monto == self.minimo and not self.permite_minimo):
            raise forms.ValidationError(
                f'El monto {"no puede ser menor a" if self.permite_minimo else "debe ser mayor a"} {self.minimo}.')
        return monto
