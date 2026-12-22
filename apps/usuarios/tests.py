from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import User


class DocumentoUsuarioTest(TestCase):
    def test_se_guarda_y_es_opcional(self):
        admin = User.objects.create_user('admin', password='x', first_name='Ana')
        grupo = Group.objects.create(name='ADMIN')
        admin.groups.add(grupo)
        self.client.force_login(admin)
        url = reverse('usuarios:usuarios_modificar', args=[admin.pk])
        datos = {'first_name': 'Ana', 'username': 'admin', 'grupos': [grupo.pk]}
        for documento, esperado in (('1234567', '1234567'), ('', None)):
            self.client.post(url, {**datos, 'documento': documento})
            admin.refresh_from_db()
            self.assertEqual(admin.documento, esperado)
