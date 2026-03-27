from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

class MySeleniumTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        opts = Options()
        opts.add_argument("-headless")
        # Si tu sistema usa firefox-esr y Selenium no lo detecta, descomenta esta línea:
        # opts.binary_location = "/usr/bin/firefox-esr"

        cls.selenium = WebDriver(options=opts)
        cls.selenium.implicitly_wait(5)

        # ÚNICO objeto creado por ORM en esta práctica:
        # el superusuario inicial exigido por el enunciado
        user = User.objects.create_user("isard", "isard@isardvdi.com", "pirineus")
        user.is_superuser = True
        user.is_staff = True
        user.save()

    @classmethod
    def tearDownClass(cls):
        cls.selenium.quit()
        super().tearDownClass()

    def admin_login(self, username, password):
        self.selenium.get(f"{self.live_server_url}/admin/login/")
        self.assertEqual(self.selenium.title, "Log in | Django site admin")

        username_input = self.selenium.find_element(By.NAME, "username")
        username_input.clear()
        username_input.send_keys(username)

        password_input = self.selenium.find_element(By.NAME, "password")
        password_input.clear()
        password_input.send_keys(password)

        self.selenium.find_element(By.XPATH, '//input[@value="Log in"]').click()

    def create_user_from_admin(self, username, password, is_staff=False, can_view_users=False):
        wait = WebDriverWait(self.selenium, 10)

    # Ir al formulario de alta de usuario del admin
        self.selenium.get(f"{self.live_server_url}/admin/auth/user/add/")

    # Primer formulario: username + password
        wait.until(EC.presence_of_element_located((By.NAME, "username")))
        self.selenium.find_element(By.NAME, "username").send_keys(username)
        self.selenium.find_element(By.NAME, "password1").send_keys(password)
        self.selenium.find_element(By.NAME, "password2").send_keys(password)
        self.selenium.find_element(By.NAME, "_save").click()

    # Segundo formulario: permisos y flags
        wait.until(EC.presence_of_element_located((By.ID, "id_is_staff")))

        if is_staff:
            staff_checkbox = self.selenium.find_element(By.ID, "id_is_staff")
            if not staff_checkbox.is_selected():
                staff_checkbox.click()

        if can_view_users:
            wait.until(EC.presence_of_element_located((By.ID, "id_user_permissions_from")))

            permissions_select = Select(
                self.selenium.find_element(By.ID, "id_user_permissions_from")
            )

            found = False
            for option in permissions_select.options:
                if "Can view user" in option.text:
                    option.click()
                    found = True
                    break

            self.assertTrue(
                found,
                "No se encontró el permiso 'Can view user' en la lista de permisos disponibles."
            )

            add_button = wait.until(
                EC.presence_of_element_located((By.ID, "id_user_permissions_add"))
            )

            self.selenium.execute_script("arguments[0].click();", add_button)

            wait.until(EC.presence_of_element_located((By.ID, "id_user_permissions_to")))

            assigned_options = self.selenium.find_elements(
                By.XPATH,
                "//select[@id='id_user_permissions_to']/option[contains(., 'Can view user')]"
            )

            self.assertTrue(
                assigned_options,
                "El permiso 'Can view user' no se movió a la lista de permisos asignados."
            )

        self.selenium.find_element(By.NAME, "_save").click()

    def assert_element_not_present(self, by, value, message):
        try:
            self.selenium.find_element(by, value)
            self.fail(message)
        except NoSuchElementException:
            pass

    def test_staff_view_only_can_see_users_but_not_edit_them(self):
        staff_username = "visor"
        staff_password = "VisorPass_12345"

        user1 = "usuari1"
        user2 = "usuari2"
        user3 = "usuari3"
        normal_password = "UsuariPass_12345"

        # 1. Login como superadmin
        self.admin_login("isard", "pirineus")
        self.assertEqual(self.selenium.title, "Site administration | Django site admin")

        # 2. Crear usuario staff con SOLO permiso de ver usuarios
        self.create_user_from_admin(
            username=staff_username,
            password=staff_password,
            is_staff=True,
            can_view_users=True,
        )

        staff_user = User.objects.get(username=staff_username)
        self.assertTrue(staff_user.is_staff, "El usuario visor no se guardó con is_staff=True.")
        self.assertTrue(
            staff_user.user_permissions.filter(codename="view_user").exists(),
            "El usuario visor no tiene asignado el permiso view_user."
        )


        # 3. Crear 3 usuarios normales sin permisos
        self.create_user_from_admin(user1, normal_password)
        self.create_user_from_admin(user2, normal_password)
        self.create_user_from_admin(user3, normal_password)

        # 4. Cerrar sesión
        self.selenium.delete_all_cookies()

        # 5. Login con usuario staff de solo lectura
        self.admin_login(staff_username, staff_password)
        self.assertEqual(self.selenium.title, "Site administration | Django site admin")

        # 6. Ir al listado de usuarios
        self.selenium.get(f"{self.live_server_url}/admin/auth/user/")

        # 7. Comprobar que ve los 3 usuarios
        self.selenium.find_element(By.XPATH, f"//a[normalize-space()='{user1}']")
        self.selenium.find_element(By.XPATH, f"//a[normalize-space()='{user2}']")
        self.selenium.find_element(By.XPATH, f"//a[normalize-space()='{user3}']")

        # 8. Comprobar que NO puede añadir usuarios
        self.assert_element_not_present(
            By.XPATH,
            "//a[contains(@class, 'addlink')]",
            "El usuario visor no debería poder añadir usuarios."
        )

        # 9. Abrir uno de los usuarios y comprobar que NO puede editarlo
        self.selenium.find_element(By.XPATH, f"//a[normalize-space()='{user1}']").click()

        # Debe poder ver la ficha
        self.selenium.find_element(By.XPATH, f"//*[contains(text(), '{user1}')]")

        # Pero no debe tener botones de guardado
        self.assert_element_not_present(
            By.NAME,
            "_save",
            "El usuario visor no debería poder guardar cambios."
        )
        self.assert_element_not_present(
            By.NAME,
            "_continue",
            "El usuario visor no debería poder continuar editando."
        )
        self.assert_element_not_present(
            By.NAME,
            "_addanother",
            "El usuario visor no debería poder añadir otro usuario desde la ficha."
        )
