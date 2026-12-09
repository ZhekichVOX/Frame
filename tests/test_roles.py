from django.contrib.auth import get_user_model

from students.models import Student
from subgroups.models import Membership, Subgroup


def test_student_mode_cannot_open_or_post_composition(client):
    path = "/groups/1/composition/"
    assert client.get(path).status_code == 403
    assert client.post(path, {"action": "add", "name": "Недоступно"}).status_code == 403
    assert not Student.objects.filter(name="Недоступно").exists()
    response = client.post("/mode/", {"role": "teacher", "next": "/groups/1/"})
    assert response.url.startswith("/teacher/login/?next=")


def test_teacher_can_add_student_and_change_assignment(client):
    user = get_user_model().objects.create_superuser("teacher", password="test-password-only")
    response = client.post("/teacher/login/", {
        "username": user.username, "password": "test-password-only", "next": "/groups/1/",
    })
    assert response.url == "/groups/1/"
    assert "Изменить состав" in client.get(response.url).content.decode()
    path = "/groups/1/composition/"
    assert client.post(path, {"action": "add", "name": "Новый студент"}).url == path
    student = Student.objects.get(name="Новый студент")
    subgroup = Subgroup.objects.filter(group_id=1).first()
    assert client.post(path, {"action": "assign", "student": student.pk, "subgroup": subgroup.pk}).url == path
    assert Membership.objects.get(student=student).subgroup == subgroup
    assert client.post(path, {"action": "assign", "student": student.pk, "subgroup": ""}).url == path
    assert not Membership.objects.filter(student=student).exists()
    client.post("/mode/", {"role": "student", "next": "/groups/1/"})
    student_page = client.get("/groups/1/")
    assert "Изменить состав" not in student_page.content.decode()
    assert "Выйти" not in student_page.content.decode()
    assert student_page.wsgi_request.user.is_authenticated
    assert client.get(path).status_code == 403
    assert client.post("/teacher/logout/").status_code == 403
    response = client.post("/mode/", {"role": "teacher", "next": "/groups/1/"})
    assert response.url == "/groups/1/"
    assert client.get(path).status_code == 200


def test_staff_without_permissions_cannot_edit(client):
    user = get_user_model().objects.create_user("observer", is_staff=True)
    client.force_login(user)
    client.post("/mode/", {"role": "teacher", "next": "/groups/1/"})
    assert client.get("/groups/1/composition/").status_code == 403

def test_teacher_login_does_not_redirect_back_to_login(client):
    nested = "/teacher/login/?next=/teacher/login/?next=/groups/"
    response = client.get(nested)
    html = response.content.decode()
    assert '>Студент</button>' in html
    assert 'disabled>Преподаватель</button>' in html
    assert 'class="nav-link active"' in html
    response = client.post("/mode/", {"role": "teacher", "next": nested})
    assert response.url == "/teacher/login/?next=%2Fgroups%2F"
    response = client.post("/mode/", {"role": "student", "next": nested})
    assert response.url == "/groups/"


def test_composition_shows_current_assignment_next_to_student(client):
    teacher = get_user_model().objects.create_superuser("teacher-list", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher", "next": "/groups/1/"})
    html = client.get("/groups/1/composition/").content.decode()
    assert 'href="/students/1/assign/"' in html
    editor = client.get("/students/1/assign/").content.decode()
    assert 'value="1" selected>Подгруппа 1' in editor
    assert "Создать подгруппу" in editor

def test_teacher_logout_ends_session_and_restores_student_view(client):
    teacher = get_user_model().objects.create_superuser("teacher-logout", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher", "next": "/groups/1/"})
    html = client.get("/groups/1/").content.decode()
    assert "Выйти" in html and "Изменить состав" in html
    assert client.get("/teacher/logout/").status_code == 405
    response = client.post("/teacher/logout/", follow=True)
    assert response.redirect_chain == [("/", 302)]
    assert "Выйти" not in response.content.decode()
    assert client.get("/groups/1/composition/").status_code == 403

def test_teacher_manages_groups_without_leaving_frame(client):
    assert client.get("/groups/new/").status_code == 403
    teacher = get_user_model().objects.create_superuser("teacher-groups", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher", "next": "/groups/"})
    html = client.get("/groups/").content.decode()
    assert 'href="/groups/new/"' in html
    assert 'href="/groups/1/composition/#add-student"' in html
    assert 'href="/groups/1/edit/"' in html
    form = client.get("/groups/new/")
    assert "Название группы" in form.content.decode()
    assert client.post("/groups/new/", {"name": "Проверка", "course": "7"}).status_code == 200
    created = client.post("/groups/new/", {"name": "Проверка", "course": "2"})
    assert created.status_code == 302
    detail = created.url
    assert "Проверка" in client.get(detail).content.decode()
    updated = client.post(detail + "edit/", {"name": "Новая группа", "course": "3"})
    assert updated.url == detail
    assert "Новая группа" in client.get(detail).content.decode()
    assert client.post("/groups/1/delete/").status_code == 409
    assert client.get(detail + "delete/").status_code == 200
    assert client.get(detail).status_code == 200
    assert client.post(detail + "delete/").url == "/groups/"
    assert client.get(detail).status_code == 404

def test_teacher_can_expel_then_delete_student(client):
    assert client.post("/students/1/expel/").status_code == 403
    assert client.post("/students/1/delete/").status_code == 403
    teacher = get_user_model().objects.create_superuser("teacher-enrollment", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher", "next": "/students/"})
    assert "Отчислить" in client.get("/students/").content.decode()
    assert client.get("/students/1/expel/").status_code == 200
    assert Student.objects.get(pk=1).expelled_at is None
    assert client.post("/students/1/expel/").url == "/students/1/"
    assert Student.objects.get(pk=1).expelled_at is not None
    assert not Membership.objects.filter(student_id=1).exists()
    assert 'Студент 01' not in client.get("/groups/1/").content.decode()
    assert 'Студент 01' not in client.get("/students/").content.decode()
    assert 'Студент 01' in client.get("/students/?enrollment=expelled").content.decode()
    client.post("/mode/", {"role": "student", "next": "/students/"})
    assert client.get("/students/1/").status_code == 404
    assert 'Студент 01' not in client.get("/students/?enrollment=expelled").content.decode()
    client.post("/mode/", {"role": "teacher", "next": "/students/"})
    assert client.get("/students/1/delete/").status_code == 200
    assert Student.objects.filter(pk=1).exists()
    assert client.post("/students/1/delete/").url == "/students/"
    assert not Student.objects.filter(pk=1).exists()

def test_teacher_can_create_first_subgroup_and_assign_student(client):
    teacher = get_user_model().objects.create_superuser("teacher-subgroups", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher", "next": "/groups/2/"})
    assert client.get("/groups/2/").content.decode().count("Удалить группу") == 1
    student = Student.objects.create(name="Новый студент", group_id=2)
    url = "/groups/2/composition/"
    assert f'href="/students/{student.pk}/assign/"' in client.get(url).content.decode()
    assert client.post(url, {"action": "add_subgroup"}).url == url
    subgroup = Subgroup.objects.get(group_id=2, number=1)
    assert client.post(url, {"action": "assign", "student": student.pk, "subgroup": subgroup.pk}).url == url
    assert Membership.objects.get(student=student).subgroup == subgroup


def test_profile_can_create_and_assign_first_subgroup(client):
    teacher = get_user_model().objects.create_superuser("teacher-profile", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher"})
    student = Student.objects.create(name="Новый студент", group_id=2)
    url = f"/students/{student.pk}/assign/"
    assert "Создать подгруппу" in client.get(url).content.decode()
    assert client.post(url, {"action": "create"}).url == url
    subgroup = Subgroup.objects.get(group_id=2)
    assert client.post(url, {"subgroup": subgroup.pk}).url == f"/students/{student.pk}/"
    assert Membership.objects.get(student=student).subgroup == subgroup


def test_bulk_transfer_requires_confirmation_before_any_change(client):
    teacher = get_user_model().objects.create_superuser("teacher-bulk", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher"})
    unassigned = Student.objects.create(name="Без подгруппы", group_id=1)
    url = "/subgroups/2/edit/"
    html = client.get(url).content.decode()
    assert "Студент 01" in html and "Подгруппа 1" in html
    form = {"students": [1, unassigned.pk]}
    response = client.post(url, form)
    assert "Перезаписать студента" in response.content.decode()
    assert Membership.objects.get(student_id=1).subgroup_id == 1
    assert not Membership.objects.filter(student=unassigned).exists()
    assert client.post(url, dict(form, confirmation=response.context["token"])).url == "/subgroups/2/"
    assert Membership.objects.filter(student_id__in=form["students"], subgroup_id=2).count() == 2


def test_direct_transfer_from_group_composition_requires_confirmation(client):
    teacher = get_user_model().objects.create_superuser("teacher-transfer", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "teacher"})
    url = "/groups/1/composition/"
    form = {"action": "assign", "student": 1, "subgroup": 2}
    response = client.post(url, form)
    assert "Перезаписать студента" in response.content.decode()
    assert Membership.objects.get(student_id=1).subgroup_id == 1
    assert client.post(url, dict(form, confirmation=response.context["token"])).url == url
    assert Membership.objects.get(student_id=1).subgroup_id == 2


def test_student_mode_cannot_open_or_submit_subgroup_editors(client):
    teacher = get_user_model().objects.create_superuser("teacher-readonly", password="test-password-only")
    client.force_login(teacher)
    client.post("/mode/", {"role": "student", "next": "/students/1/"})
    profile = client.get("/students/1/")
    subgroup = client.get("/subgroups/1/")
    assert profile.wsgi_request.user.is_authenticated
    assert "/students/1/assign/" not in profile.content.decode()
    assert "/subgroups/1/edit/" not in subgroup.content.decode()
    for path, data in (
        ("/students/1/assign/", {"action": "create"}),
        ("/students/1/assign/", {"subgroup": "2"}),
        ("/subgroups/2/edit/", {"students": ["1"]}),
        ("/groups/1/composition/", {"action": "add_subgroup"}),
    ):
        assert client.get(path).status_code == 403
        assert client.post(path, data).status_code == 403
    assert Membership.objects.get(student_id=1).subgroup_id == 1
