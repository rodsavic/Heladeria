from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.productos.models import Iva, Medida, Producto
from apps.proveedores.models import Proveedor
from apps.usuarios.models import User

from .models import Compra


class ComprasTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='x')
        self.admin.groups.add(Group.objects.create(name='ADMIN'))
        self.client.force_login(self.admin)
        self.proveedor = Proveedor.objects.create(
            documento='80', nombre='Lácteos', telefono='1', direccion='x', correo='', usuario_creacion=1)
        medida = Medida.objects.create(descripcion='Unidad', prefijo='UNI')
        self.leche = Producto.objects.create(
            nombre='Leche', precio_actual=1, stock_actual=3, id_medida=medida, id_iva=Iva.objects.create(descripcion='10'))
        self.fruta = Producto.objects.create(
            nombre='Fruta', precio_actual=1, costo_actual=500, id_medida=medida, id_iva=Iva.objects.create(descripcion='5%'))

    def _crear(self, *filas, **extra):
        datos = {
            'proveedor': self.proveedor.pk, 'nro_comprobante': '001-001-1',
            'detalle-TOTAL_FORMS': len(filas), 'detalle-INITIAL_FORMS': 0, **extra,
        }
        for i, (producto, cantidad, total) in enumerate(filas):
            datos.update({f'detalle-{i}-producto': producto, f'detalle-{i}-cantidad': cantidad, f'detalle-{i}-total': total})
        return self.client.post(reverse('compras:crear_compra'), datos)

    def test_registrar(self):
        self._crear((self.leche.pk, '2', '110.000'), (self.fruta.pk, '1.5', '21.000'), ('', '1', ''))
        compra = Compra.objects.get()
        self.assertEqual((compra.total_compra, compra.total_iva_10, compra.total_iva_5), (131_000, 10_000, 1_000))
        self.assertEqual(compra.usuario_creacion, self.admin.pk)
        self.assertEqual(sorted(compra.detalles.values_list('cantidad_producto', flat=True)), [1.5, 2])
        self.leche.refresh_from_db()
        self.fruta.refresh_from_db()
        self.assertEqual((self.leche.costo_actual, self.leche.stock_actual), (55_000, 3))
        self.assertEqual(self.fruta.costo_actual, 500)
        self.assertContains(self.client.get(reverse('compras:compras')), '131.000')
        self.assertContains(self.client.get(reverse('compras:detalle', args=[compra.pk])), 'Leche')

    def test_filas_invalidas_no_guardan_nada(self):
        for filas in ([('', '1', '')], [(self.leche.pk, '0', '100')], [(self.leche.pk, '1', '0')],
                      [(self.leche.pk, '1', '100'), (self.fruta.pk, '1', '')]):
            with self.subTest(filas):
                self.assertEqual(self._crear(*filas).status_code, 200)
        self.assertFalse(Compra.objects.exists())

    def test_doble_envio(self):
        for _ in range(2):
            self._crear((self.leche.pk, '1', '1.000'), token_envio='abc')
        self.assertEqual(Compra.objects.count(), 1)

    def test_anular(self):
        self._crear((self.leche.pk, '1', '1.000'))
        url = reverse('compras:anular_compra', args=[Compra.objects.get().pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertEqual(Compra.objects.get().estado, Compra.ESTADO_ANULADA)

    def test_sin_permiso(self):
        self.client.force_login(User.objects.create_user('otro', password='x'))
        self._crear((self.leche.pk, '1', '1.000'))
        self.assertFalse(Compra.objects.exists())

    def test_no_se_borra_lo_que_tiene_compras(self):
        self._crear((self.leche.pk, '1', '1.000'))
        for url in (reverse('proveedores:eliminar_proveedor', args=[self.proveedor.pk]),
                    reverse('productos:eliminar_producto', args=[self.leche.pk])):
            respuesta = self.client.post(url, follow=True)
            self.assertContains(respuesta, 'tiene operaciones registradas')
        self.assertTrue(Proveedor.objects.exists())
        self.client.post(reverse('productos:eliminar_producto', args=[self.fruta.pk]))
        self.assertFalse(Producto.objects.filter(pk=self.fruta.pk).exists())
