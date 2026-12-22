from datetime import timedelta

from django.contrib.auth.models import Group, Permission
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.montos import parsear_monto
from apps.tipo_pago.models import TipoPago
from apps.usuarios.models import User
from apps.ventas.models import Venta, VentaTipoDePago

from .models import Caja, MovimientoCaja


class ParsearMontoTest(SimpleTestCase):
    def test_formatos(self):
        for texto, esperado in (
            ('1500', 1500), ('1.500', 1500), ('1,500', 1500), ('Gs. 1.500.000', 1500000), ('1.500,5', 1500.5),
            ('-1.000', -1000), ('abc', None), ('1.50.0', None), ('nan', None), ('1e5', None),
        ):
            with self.subTest(texto):
                self.assertEqual(parsear_monto(texto), esperado)


class CajaTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user('admin', password='x')
        self.admin.groups.add(Group.objects.create(name='ADMIN'))
        self.client.force_login(self.admin)

    def _abrir(self, saldo='100.000'):
        return self.client.post(reverse('caja:abrir'), {'saldo_inicial': saldo})

    def _venta(self, monto, id_tipo_pago, fecha=None):
        cliente = Cliente.objects.create(documento='1', nombre='A', apellido='B', correo='', celular='')
        TipoPago.objects.get_or_create(id_tipo_pago=id_tipo_pago, defaults={'descripcion': str(id_tipo_pago)})
        venta = Venta.objects.create(
            fecha_venta=fecha or timezone.now(), total_iva_10=0, total_iva_5=0, total_venta=monto,
            usuario_creacion=self.admin.pk, id_cliente=cliente)
        VentaTipoDePago.objects.create(id_venta=venta, id_tipo_pago_id=id_tipo_pago, monto=monto)

    def test_ciclo_completo(self):
        self._venta(7_000, 1, timezone.now() - timedelta(hours=1))  # antes de abrir: no cuenta
        self._abrir()
        self._venta(20_000, 1)
        self._venta(50_000, 2)  # POS: no cuenta
        self.client.post(reverse('caja:ingreso'), {'monto': '10.000', 'concepto': 'Cambio'})
        self.client.post(reverse('caja:egreso'), {'monto': '5.000', 'concepto': 'Hielo'})

        caja = Caja.actual()
        self.assertEqual(caja.usuario, self.admin)
        self.assertEqual(caja.ventas_en_efectivo(), 20_000)
        self.assertEqual(caja.saldo_teorico(), 125_000)
        self.assertContains(self.client.get(reverse('caja:caja')), '125.000')
        self.assertContains(self.client.get(reverse('caja:cerrar')), 'value="125.000"')

        self.client.post(reverse('caja:cerrar'), {'saldo_cierre': '124.000'})
        caja.refresh_from_db()
        self.assertEqual((caja.estado, caja.saldo_cierre), (Caja.ESTADO_CERRADA, 124_000))
        self._venta(9_000, 1)  # despues del cierre: no cuenta
        self.assertEqual(caja.diferencia(), -1_000)
        self.assertContains(self.client.get(reverse('caja:detalle', args=[caja.pk])), '-1.000')
        self.assertContains(self.client.get(reverse('caja:caja')), 'No hay una caja abierta')

    def test_no_permite_dos_cajas_abiertas(self):
        self._abrir()
        self._abrir()
        self.assertEqual(Caja.objects.count(), 1)

    def test_sin_caja_abierta_no_se_mueve_ni_se_cierra(self):
        self.assertRedirects(
            self.client.post(reverse('caja:ingreso'), {'monto': '1', 'concepto': 'x'}), reverse('caja:caja'))
        self.assertRedirects(self.client.post(reverse('caja:cerrar'), {'saldo_cierre': '1'}), reverse('caja:caja'))
        self.assertFalse(MovimientoCaja.objects.exists())

    def test_montos_invalidos(self):
        self.assertEqual(self._abrir('-1').status_code, 200)
        self.assertEqual(self._abrir('abc').status_code, 200)
        self.assertFalse(Caja.objects.exists())
        self._abrir('0')
        self.assertEqual(
            self.client.post(reverse('caja:egreso'), {'monto': '0', 'concepto': 'x'}).status_code, 200)
        self.assertFalse(MovimientoCaja.objects.exists())

    def test_permisos(self):
        cajero = User.objects.create_user('cajero', password='x')
        self.client.force_login(cajero)
        self.assertRedirects(
            self.client.get(reverse('caja:caja')), f"/?next={reverse('caja:caja')}", fetch_redirect_response=False)

        cajero.user_permissions.set(Permission.objects.filter(codename__in=['view_caja', 'add_caja']))
        self.assertContains(self.client.get(reverse('caja:caja')), reverse('caja:abrir'))
        self._abrir()
        respuesta = self.client.get(reverse('caja:caja'))
        self.assertNotContains(respuesta, reverse('caja:cerrar'))
        self.client.post(reverse('caja:cerrar'), {'saldo_cierre': '0'})
        self.assertIsNotNone(Caja.actual())
