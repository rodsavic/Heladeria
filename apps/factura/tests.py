from datetime import date
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings

from apps.clientes.models import Cliente
from apps.configuracion.models import ConfiguracionEmpresa
from apps.factura.correo_respaldo import enviar_factura_gmail
from apps.factura.facturasend_service import obtener_xml
from apps.factura.models import Factura
from apps.ventas.models import Venta

PDF = b'%PDF-1.4 kude'
XML = b'<?xml version="1.0"?><rDE></rDE>'
CDC = '0' * 44


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    EMAIL_HOST_USER='heladeria@gmail.com',
    EMAIL_HOST_PASSWORD='clave-de-aplicacion',
    DEFAULT_FROM_EMAIL='heladeria@gmail.com',
    # Los tests no deben depender de las credenciales del .env local.
    GMAIL_CLIENT_ID='', GMAIL_CLIENT_SECRET='', GMAIL_REFRESH_TOKEN='',
)
class EnvioGmailTest(TestCase):
    def setUp(self):
        self.configuracion = ConfiguracionEmpresa.objects.create(
            nombre_empresa='Empresa', ruc='80000000-1', direccion='Asunción', nro_timbrado='12345678',
            vigencia_timbrado_desde=date(2026, 1, 1),
            facturasend_url='https://api.facturasend.com.py/tenant',
        )
        cliente = Cliente.objects.create(
            documento='1234567', nombre='Juan', apellido='Pérez', correo='juan@correo.com', celular='',
        )
        venta = Venta.objects.create(
            total_iva_10=10_000, total_iva_5=0, total_venta=110_000, usuario_creacion=1, id_cliente=cliente,
        )
        self.factura = Factura.objects.create(
            nro_factura='001-001-0000001', id_venta=venta, nombre_empresa='Empresa', ruc_empresa='80000000-1',
            cdc=CDC, estado_sifen=Factura.ESTADO_SIFEN_APROBADO,
        )

    def _cliente(self, pdf=PDF, xml=XML):
        cliente = mock.patch('apps.factura.facturasend_service.FacturaSendClient').start()
        self.addCleanup(mock.patch.stopall)
        cliente.return_value.obtener_kude_pdf.return_value = pdf
        cliente.return_value.obtener_xml.return_value = xml
        return cliente

    def test_envia_kude_y_xml_al_cliente(self):
        self._cliente()
        ok, mensaje = enviar_factura_gmail(self.factura, self.configuracion)

        self.assertTrue(ok, mensaje)
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['juan@correo.com'])
        self.assertIn('110.000 Gs.', correo.body)
        nombres = [adjunto[0] for adjunto in correo.attachments]
        self.assertEqual(nombres, ['KuDE-001-001-0000001.pdf', f'{CDC}.xml'])
        self.factura.refresh_from_db()
        self.assertIsNotNone(self.factura.fecha_email_respaldo)

    def test_sin_xml_envia_solo_kude(self):
        self._cliente(xml={'success': False, 'error': 'No encontrado'})
        ok, mensaje = enviar_factura_gmail(self.factura, self.configuracion, 'otro@correo.com')

        self.assertTrue(ok, mensaje)
        self.assertEqual(mail.outbox[0].to, ['otro@correo.com'])
        self.assertEqual(len(mail.outbox[0].attachments), 1)

    def test_sin_kude_no_envia(self):
        self._cliente(pdf={'success': False, 'error': 'Caído'})
        ok, _ = enviar_factura_gmail(self.factura, self.configuracion)

        self.assertFalse(ok)
        self.assertEqual(len(mail.outbox), 0)

    def test_factura_no_aprobada_no_envia(self):
        self.factura.estado_sifen = Factura.ESTADO_SIFEN_RECHAZADO
        ok, _ = enviar_factura_gmail(self.factura, self.configuracion)
        self.assertFalse(ok)

    @override_settings(EMAIL_HOST_PASSWORD='')
    def test_sin_configurar_no_envia(self):
        ok, mensaje = enviar_factura_gmail(self.factura, self.configuracion)
        self.assertFalse(ok)
        self.assertIn('no está configurado', mensaje)

    def test_obtener_xml_acepta_bom(self):
        self._cliente(xml=b'\xef\xbb\xbf' + XML)
        xml, error = obtener_xml(self.factura, self.configuracion)
        self.assertIsNone(error)
        self.assertTrue(xml.endswith(b'</rDE>'))


@override_settings(
    EMAIL_BACKEND='apps.factura.gmail_api_backend.GmailApiBackend',
    GMAIL_CLIENT_ID='id', GMAIL_CLIENT_SECRET='secreto', GMAIL_REFRESH_TOKEN='refresh',
)
class GmailApiBackendTest(TestCase):
    def test_pide_token_y_envia_mensaje_codificado(self):
        import base64
        import json

        from apps.factura import gmail_api_backend

        gmail_api_backend._token.update(valor=None, vence=0.0)
        llamadas = []

        def falso_llamar(url, data, headers):
            llamadas.append((url, data, headers))
            if url == gmail_api_backend.TOKEN_URL:
                return {'access_token': 'tok', 'expires_in': 3600}
            return {'id': 'abc'}

        with mock.patch.object(gmail_api_backend, '_llamar', side_effect=falso_llamar):
            correo = mail.EmailMessage('Asunto', 'Cuerpo', 'yo@gmail.com', ['cliente@correo.com'])
            correo.attach('KuDE.pdf', PDF, 'application/pdf')
            self.assertEqual(correo.send(), 1)

        self.assertEqual([url for url, _, _ in llamadas], [gmail_api_backend.TOKEN_URL, gmail_api_backend.SEND_URL])
        _, data, headers = llamadas[1]
        self.assertEqual(headers['Authorization'], 'Bearer tok')
        crudo = base64.urlsafe_b64decode(json.loads(data)['raw'])
        self.assertIn(b'To: cliente@correo.com', crudo)
        self.assertIn(b'KuDE.pdf', crudo)

    def test_error_de_api_se_informa(self):
        from apps.factura import gmail_api_backend

        gmail_api_backend._token.update(valor=None, vence=0.0)
        with mock.patch.object(gmail_api_backend, '_llamar', side_effect=gmail_api_backend.GmailApiError('401')):
            with self.assertRaises(gmail_api_backend.GmailApiError):
                mail.EmailMessage('A', 'B', 'yo@gmail.com', ['c@correo.com']).send()


class FacturaAgrupadaTest(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.utils import timezone

        from apps.productos.models import Iva, Medida, Producto
        from apps.tipo_pago.models import TipoPago
        from apps.ventas.models import VentaDetalle, VentaTipoDePago

        ConfiguracionEmpresa.objects.create(
            nombre_empresa='Empresa', ruc='80000000-1', direccion='Asunción', nro_timbrado='12345678',
            vigencia_timbrado_desde=date(2026, 1, 1),
        )
        medida = Medida.objects.create(descripcion='Unidad', prefijo='UNI', codigo_set=77)
        iva = Iva.objects.create(descripcion='10')
        self.producto = Producto.objects.create(nombre='Helado', precio_actual=11_000, id_medida=medida, id_iva=iva)
        self.efectivo = TipoPago.objects.create(descripcion='Efectivo')
        self.cliente_venta = Cliente.objects.create(documento='111', nombre='Ocasional', apellido='', correo='', celular='')
        self.cliente_factura = Cliente.objects.create(
            documento='2222222', nombre='Ana', apellido='Gómez', correo='ana@correo.com', celular='',
        )
        self.ventas = []
        ahora = timezone.now()
        for monto in (11_000, 22_000, 33_000):
            venta = Venta.objects.create(
                total_iva_10=monto / 11, total_iva_5=0, total_venta=monto, usuario_creacion=1,
                id_cliente=self.cliente_venta, fecha_venta=ahora,
            )
            VentaDetalle.objects.create(
                id_venta=venta, id_producto=self.producto, cantidad_producto=monto / 11_000, total_detalle=monto,
            )
            VentaTipoDePago.objects.create(id_venta=venta, id_tipo_pago=self.efectivo, monto=monto)
            self.ventas.append(venta)

        usuario = get_user_model().objects.create_superuser('admin', 'admin@example.com', 'clave')
        self.client.force_login(usuario)

    def _emitir(self, ventas, cliente=None):
        return self.client.post('/factura/emitir-agrupada/', {
            'ventas': [v.id_venta for v in ventas],
            'cliente': (cliente or self.cliente_factura).id_cliente,
            'tipo_factura': Factura.TIPO_CONTADO,
        })

    def test_una_factura_para_varias_ventas_con_cliente_elegido(self):
        from apps.factura.facturasend_payload import construir_documento

        respuesta = self._emitir(self.ventas[:2])

        factura = Factura.objects.get()
        self.assertRedirects(respuesta, f'/factura/detalle/{factura.id_factura}/', fetch_redirect_response=False)
        self.assertEqual(factura.id_venta, self.ventas[0])
        self.assertEqual(factura.cliente, self.cliente_factura)
        self.assertEqual(factura.total, 33_000)
        self.assertEqual(factura.forma_pago, 'Efectivo: 33000')

        documento = construir_documento(factura)
        self.assertEqual(documento['cliente']['documentoNumero'], '2222222')
        # El mismo producto de las dos ventas va en una sola linea.
        self.assertEqual(len(documento['items']), 1)
        self.assertEqual(documento['items'][0]['cantidad'], 3)
        self.assertEqual(documento['items'][0]['precioUnitario'], 11_000)
        self.assertEqual(documento['condicion']['entregas'], [{'tipo': 1, 'monto': 33_000, 'moneda': 'PYG'}])

        detalle = self.client.get(f'/factura/detalle/{factura.id_factura}/')
        self.assertContains(detalle, 'Ana Gómez')
        self.assertEqual(detalle.context['factura'].total, 33_000)
        self.assertEqual(
            [(l.descripcion_mostrar, l.cantidad_producto, l.total_detalle) for l in detalle.context['detalles']],
            [('Helado', 3, 33_000)],
        )

    def test_agrupa_por_producto_y_precio(self):
        from apps.factura.facturasend_payload import construir_documento
        from apps.productos.models import Producto
        from apps.ventas.models import VentaDetalle

        agua = Producto.objects.create(
            nombre='Agua', precio_actual=5_500, id_medida=self.producto.id_medida, id_iva=self.producto.id_iva,
        )
        # Venta 1: Helado x1 (11.000) + Agua x2; venta 2: Helado x2; venta 3: Helado x3.
        VentaDetalle.objects.create(id_venta=self.ventas[0], id_producto=agua, cantidad_producto=2, total_detalle=11_000)
        # El mismo producto a otro precio (ej. PedidosYa) no se mezcla: cambiaria el precio unitario.
        VentaDetalle.objects.create(
            id_venta=self.ventas[2], id_producto=self.producto, cantidad_producto=1, total_detalle=14_000,
        )

        self._emitir(self.ventas)
        items = construir_documento(Factura.objects.get())['items']

        resumen = [(i['descripcion'], i['cantidad'], i['precioUnitario']) for i in items]
        self.assertEqual(resumen, [('Helado', 6, 11_000), ('Agua', 2, 5_500), ('Helado', 1, 14_000)])

    def test_ventas_agrupadas_quedan_facturadas_y_bloqueadas(self):
        self._emitir(self.ventas[:2])
        factura = Factura.objects.get()

        # No se pueden volver a facturar, ni solas ni en otro grupo.
        self._emitir(self.ventas[1:])
        self.assertEqual(Factura.objects.count(), 1)
        self.client.post(f'/factura/emitir/{self.ventas[1].id_venta}/', {'tipo_factura': Factura.TIPO_CONTADO})
        self.assertEqual(Factura.objects.count(), 1)

        # La grilla las muestra facturadas y no permite editarlas.
        grilla = self.client.get('/ventas/')
        self.assertContains(grilla, f'/factura/detalle/{factura.id_factura}/', count=4)
        respuesta = self.client.get(f'/ventas/editar_venta/{self.ventas[1].id_venta}')
        self.assertRedirects(respuesta, '/ventas/', fetch_redirect_response=False)

        # Anular desde cualquiera de las ventas anula la factura completa.
        self.client.post(f'/factura/anular/{self.ventas[1].id_venta}/')
        factura.refresh_from_db()
        self.assertEqual(factura.estado, Factura.ESTADO_ANULADA)

    def test_pendientes_del_dia_omite_las_facturadas(self):
        from django.utils import timezone

        self.client.post(f'/factura/emitir/{self.ventas[0].id_venta}/', {'tipo_factura': Factura.TIPO_CONTADO})
        respuesta = self.client.get(f'/factura/emitir-agrupada/?fecha={timezone.localdate():%Y-%m-%d}')

        self.assertEqual(list(respuesta.context['ventas']), self.ventas[1:])
        self.assertEqual(respuesta.context['total'], 55_000)
        self.assertEqual(respuesta.context['cliente_sugerido'], self.cliente_venta.id_cliente)

    def test_sin_cliente_no_emite(self):
        respuesta = self.client.post('/factura/emitir-agrupada/', {'ventas': [self.ventas[0].id_venta]})
        self.assertEqual(Factura.objects.count(), 0)
        self.assertEqual(respuesta.status_code, 302)


@override_settings(EMAIL_HOST_USER='')
class ListadoFacturasTest(TestCase):
    URL = '/factura/'

    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Group

        patch = mock.patch.object(
            ConfiguracionEmpresa, 'facturasend_api_key', new_callable=mock.PropertyMock, return_value='clave',
        )
        patch.start()
        self.addCleanup(patch.stop)
        ConfiguracionEmpresa.objects.create(
            nombre_empresa='Empresa', ruc='80000000-1', direccion='Asunción', nro_timbrado='12345678',
            vigencia_timbrado_desde=date(2026, 1, 1), facturasend_url='https://api.facturasend.com.py/tenant',
        )
        self.juan = Cliente.objects.create(documento='111', nombre='Juan', apellido='Pérez', correo='j@c.com', celular='')
        self.ana = Cliente.objects.create(documento='222', nombre='Ana', apellido='Gómez', correo='', celular='')
        self.aprobada = self._factura('001-001-0000001', cdc=CDC, estado_sifen=Factura.ESTADO_SIFEN_APROBADO)
        self.no_enviada = self._factura('001-001-0000002', id_cliente=self.ana)
        self.anulada = self._factura('001-001-0000003', estado=Factura.ESTADO_ANULADA)

        # Sin permisos propios: el grupo ADMIN alcanza.
        self.admin = get_user_model().objects.create_user('jefa', password='clave')
        self.admin.groups.add(Group.objects.get_or_create(name='ADMIN')[0])
        self.vendedor = get_user_model().objects.create_user('vendedor', password='clave')
        self.client.force_login(self.admin)

    def _factura(self, nro, **campos):
        venta = Venta.objects.create(
            total_iva_10=1_000, total_iva_5=0, total_venta=11_000, usuario_creacion=1, id_cliente=self.juan,
        )
        return Factura.objects.create(nro_factura=nro, id_venta=venta, **campos)

    def _nros(self, **filtros):
        return {f.nro_factura[-1] for f in self.client.get(self.URL, filtros).context['items_page']}

    def test_solo_admin(self):
        self.client.force_login(self.vendedor)
        self.assertEqual(self.client.get(self.URL).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.get(self.URL).status_code, 302)

    def test_lista_todas_y_ofrece_acciones_segun_estado(self):
        respuesta = self.client.get(self.URL)
        self.assertEqual(self._nros(), {'1', '2', '3'})
        self.assertContains(respuesta, 'class="btn btn-limpiar btn-sm btn-correo"', count=1)
        self.assertContains(respuesta, f'/factura/email/{self.aprobada.id_factura}/')
        self.assertContains(respuesta, 'title="Anular factura"', count=2)
        self.assertContains(respuesta, 'title="Ver factura"', count=3)

    def test_filtros(self):
        self.assertEqual(self._nros(estado='ANULADA'), {'3'})
        self.assertEqual(self._nros(estado_sifen='2'), {'1'})
        self.assertEqual(self._nros(buscar='0000002'), {'2'})
        # Se busca por el receptor de la factura, no por el cliente de la venta.
        self.assertEqual(self._nros(buscar='Ana'), {'2'})
        self.assertEqual(self._nros(buscar='Juan'), {'1', '3'})
        self.assertEqual(self._nros(fecha_hasta='2000-01-01'), set())
        self.assertEqual(self._nros(estado='x', estado_sifen='x', fecha_desde='x'), {'1', '2', '3'})

    def test_total_de_agrupadas_sin_consultas_por_fila(self):
        otra = self._factura('001-001-0000004')
        otra.ventas.set([otra.id_venta, self.anulada.id_venta])
        with self.assertNumQueries(2):
            facturas = list(Factura.objects.select_related('id_venta').prefetch_related('ventas'))
            totales = {f.nro_factura[-1]: f.total for f in facturas}
        self.assertEqual(totales, {'1': 11_000, '2': 11_000, '3': 11_000, '4': 22_000})

    def test_anular_vuelve_al_listado(self):
        volver = '/factura/?estado=EMITIDA'
        with mock.patch('apps.factura.views.inutilizar_numero', return_value=(True, '')):
            respuesta = self.client.post(
                f'/factura/anular/{self.no_enviada.id_venta_id}/', {'next': volver},
            )
        self.assertRedirects(respuesta, volver)
        self.no_enviada.refresh_from_db()
        self.assertEqual(self.no_enviada.estado, Factura.ESTADO_ANULADA)

    def test_enviar_correo_vuelve_al_listado(self):
        with mock.patch('apps.factura.views.reenviar_email', return_value=(True, 'ok')) as reenviar:
            respuesta = self.client.post(
                f'/factura/email/{self.aprobada.id_factura}/', {'next': self.URL, 'email': 'x@y.com'},
            )
        self.assertRedirects(respuesta, self.URL)
        self.assertEqual(reenviar.call_args.args[2], 'x@y.com')

    def test_detalle_vuelve_al_listado(self):
        url = f'/factura/detalle/{self.aprobada.id_factura}/'
        self.assertEqual(self.client.get(url, {'next': self.URL}).context['url_volver'], self.URL)
        self.assertEqual(self.client.get(url, {'next': 'https://malo.com'}).context['url_volver'], '/ventas/')
