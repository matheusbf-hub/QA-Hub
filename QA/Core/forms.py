from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    UserCreationForm,
)

from .models import (
    Time,
    acao,
    build,
    chamado,
    casoteste,
    ExecucaoTeste,
    evidencia,
    grupo,
    historico,
    module,
    planoteste,
    projeto,
    subgrupo,
    usuario,
    versao,
)

User = get_user_model()


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Usuário ou e-mail",
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "Seu nome de usuário ou e-mail",
            }
        ),
    )
    password = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "placeholder": "Sua senha",
            }
        ),
    )

    def clean(self):
        identifier = self.cleaned_data.get("username")
        if identifier and "@" in identifier:
            matches = list(
                User._default_manager.filter(email__iexact=identifier)[:2]
            )
            if len(matches) == 1:
                self.cleaned_data["username"] = matches[0].get_username()
            elif len(matches) > 1:
                raise forms.ValidationError(self.get_invalid_login_error())

        return super().clean()


class CadastroUsuarioForm(UserCreationForm):
    nome = forms.CharField(
        label="Nome completo",
        max_length=100,
        widget=forms.TextInput(
            attrs={"autocomplete": "name", "placeholder": "Seu nome completo"}
        ),
    )
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": "voce@exemplo.com"}
        ),
    )
    time = forms.ModelChoiceField(
        label="Equipe",
        queryset=Time.objects.order_by("nome"),
        empty_label="Selecione sua equipe",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")
        labels = {"username": "Nome de usuário"}
        widgets = {
            "username": forms.TextInput(
                attrs={
                    "autocomplete": "username",
                    "placeholder": "Escolha um nome de usuário",
                }
            )
        }

    field_order = ("nome", "email", "username", "time", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password2"].label = "Confirme sua senha"

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        if usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Este e-mail já está associado a um usuário.")
        return email


class PerfilUsuarioForm(forms.ModelForm):
    sobrenome = forms.CharField(
        label="Sobrenome",
        required=False,
        max_length=100,
        empty_value=None,
    )
    username = forms.CharField(
        label="Nome de login",
        max_length=150,
        widget=forms.TextInput(
            attrs={"autocomplete": "username", "placeholder": "Nome para entrar"}
        ),
    )
    usuario = forms.CharField(
        label="Usuário do perfil",
        required=False,
        max_length=50,
        empty_value=None,
        help_text="Identificador separado do nome de login.",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "placeholder": "Informe o usuário do perfil",
            }
        ),
    )

    class Meta:
        model = usuario
        fields = ("nome", "sobrenome", "email", "usuario", "time")
        labels = {
            "nome": "Nome",
            "email": "E-mail",
            "time": "Equipe",
        }
        help_texts = {
            "time": "A troca de equipe altera os chamados e dados disponíveis.",
        }

    field_order = ("nome", "sobrenome", "email", "username", "usuario", "time")

    def __init__(self, *args, auth_user, **kwargs):
        self.auth_user = auth_user
        super().__init__(*args, **kwargs)
        self.fields["username"].initial = auth_user.get_username()
        self.fields["time"].queryset = Time.objects.order_by("nome")

    def clean_username(self):
        username = self.cleaned_data["username"]
        if (
            User._default_manager.filter(username__iexact=username)
            .exclude(pk=self.auth_user.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "Já existe uma conta com este nome de login."
            )
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if (
            User._default_manager.filter(email__iexact=email)
            .exclude(pk=self.auth_user.pk)
            .exists()
        ):
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        if (
            usuario.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "Este e-mail já está associado a outro perfil."
            )
        return email


class PerfilPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Senha atual"
        self.fields["new_password1"].label = "Nova senha"
        self.fields["new_password2"].label = "Confirme a nova senha"


class TimeForm(forms.ModelForm):
    class Meta:
        model = Time
        fields = ("nome",)
        labels = {"nome": "Nome do time"}
        widgets = {
            "nome": forms.TextInput(
                attrs={
                    "autocomplete": "organization",
                    "placeholder": "Ex.: Equipe de Qualidade",
                    "autofocus": True,
                    "id": "id_time_nome",
                }
            )
        }


class ProjetoForm(forms.ModelForm):
    class Meta:
        model = projeto
        fields = ("nome",)
        labels = {"nome": "Nome do projeto"}
        widgets = {
            "nome": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Portal QA",
                    "autocomplete": "off",
                    "autofocus": True,
                }
            )
        }


class ModuloForm(forms.ModelForm):
    class Meta:
        model = module
        fields = ("nome", "descricao", "time")
        labels = {
            "nome": "Nome do módulo",
            "descricao": "Descrição",
            "time": "Time",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Portal QA"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Descreva o módulo"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["time"].queryset = Time.objects.order_by("nome")
        self.fields["time"].empty_label = "Selecione um time"


class VersaoForm(forms.ModelForm):
    class Meta:
        model = versao
        fields = ("nome", "descricao", "data_lancamento", "time")
        labels = {
            "nome": "Versão",
            "descricao": "Descrição",
            "data_lancamento": "Data de lançamento",
            "time": "Time",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: 2.0.0"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Descreva esta versão"}
            ),
            "data_lancamento": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_lancamento"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["time"].queryset = Time.objects.order_by("nome")
        self.fields["time"].empty_label = "Selecione um time"


class BuildForm(forms.ModelForm):
    class Meta:
        model = build
        fields = ("nome", "descricao")
        labels = {
            "nome": "Identificação do build",
            "descricao": "Descrição",
        }
        widgets = {
            "nome": forms.TextInput(
                attrs={"placeholder": "Ex.: 2.0.0-rc1"}
            ),
            "descricao": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Notas ou detalhes deste build (opcional)",
                }
            ),
        }

    def __init__(self, *args, versao, **kwargs):
        self.versao = versao
        super().__init__(*args, **kwargs)

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        builds_iguais = build.objects.filter(
            versao=self.versao,
            nome__iexact=nome,
        )
        if self.instance.pk:
            builds_iguais = builds_iguais.exclude(pk=self.instance.pk)
        if builds_iguais.exists():
            raise forms.ValidationError(
                "Este build já está cadastrado para esta versão."
            )
        return nome


class ClassificacaoForm(forms.ModelForm):
    class Meta:
        model = grupo
        fields = ("nome", "descricao", "time")
        labels = {
            "nome": "Nome do grupo",
            "descricao": "Descrição",
            "time": "Time",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Defeitos"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Descreva o grupo"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["time"].queryset = Time.objects.order_by("nome")
        self.fields["time"].empty_label = "Selecione um time"


class AcaoForm(forms.ModelForm):
    class Meta:
        model = acao
        fields = ("nome", "descricao")
        labels = {"nome": "Nome da ação", "descricao": "Descrição"}
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Corrigir"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Descreva a ação"}
            ),
        }


class SubgrupoForm(forms.ModelForm):
    class Meta:
        model = subgrupo
        fields = ("nome", "descricao", "grupo")
        labels = {
            "nome": "Nome do subgrupo",
            "descricao": "Descrição",
            "grupo": "Grupo",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Acesso"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Descreva o subgrupo"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["grupo"].queryset = grupo.objects.order_by("nome")
        self.fields["grupo"].empty_label = "Selecione um grupo"


class ResponsavelChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return " ".join(filter(None, (obj.nome, obj.sobrenome)))


class BuildChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.versao.nome} — {obj.nome}"


class ChamadoForm(forms.ModelForm):
    atribuido_para = ResponsavelChoiceField(
        queryset=usuario.objects.none(),
        label="Responsável",
    )
    build = BuildChoiceField(
        queryset=build.objects.none(),
        required=False,
        label="Build",
    )

    class Meta:
        model = chamado
        fields = (
            "titulo",
            "descricao",
            "data_previsao",
            "projeto",
            "modulo",
            "versao",
            "build",
            "grupo",
            "subgrupo",
            "acao",
            "prioridade",
            "impacto",
            "atribuido_para",
            "status",
        )
        labels = {
            "titulo": "Título",
            "descricao": "Descrição",
            "data_previsao": "Previsão de conclusão",
            "projeto": "Projeto",
            "modulo": "Módulo",
            "versao": "Versão",
            "build": "Build",
            "grupo": "Grupo",
            "subgrupo": "Subgrupo",
            "acao": "Ação",
            "prioridade": "Prioridade",
            "impacto": "Impacto",
            "atribuido_para": "Responsável",
            "status": "Situação",
        }
        widgets = {
            "titulo": forms.TextInput(attrs={"placeholder": "Resumo do chamado"}),
            "descricao": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Descreva a solicitação"}
            ),
            "data_previsao": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
        }

    def __init__(self, *args, perfil, incluir_status=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_previsao"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["grupo"].queryset = grupo.objects.filter(
            time=perfil.time
        ).order_by("nome")
        self.fields["projeto"].queryset = projeto.objects.order_by("nome")
        self.fields["projeto"].empty_label = "Selecione um projeto"
        self.fields["modulo"].queryset = module.objects.filter(
            time=perfil.time
        ).order_by("nome")
        self.fields["versao"].queryset = versao.objects.filter(
            time=perfil.time
        ).order_by("-data_lancamento", "nome")
        self.fields["build"].queryset = (
            build.objects.filter(versao__time=perfil.time)
            .select_related("versao")
            .order_by("versao__nome", "nome")
        )
        self.fields["build"].empty_label = "Sem build associado"
        self.fields["build"].help_text = (
            "O build deve pertencer à versão selecionada."
        )
        self.fields["subgrupo"].queryset = subgrupo.objects.filter(
            grupo__time=perfil.time
        ).select_related("grupo").order_by("nome")
        self.fields["acao"].queryset = acao.objects.order_by("nome")
        self.fields["atribuido_para"].queryset = usuario.objects.filter(
            time=perfil.time
        ).order_by("nome")
        if not incluir_status:
            self.fields.pop("status")

    def clean(self):
        cleaned_data = super().clean()
        classificacao = cleaned_data.get("grupo")
        item_subgrupo = cleaned_data.get("subgrupo")
        if (
            classificacao
            and item_subgrupo
            and item_subgrupo.grupo_id != classificacao.pk
        ):
            self.add_error(
                "subgrupo",
                "Selecione um subgrupo pertencente ao grupo escolhido.",
            )
        versao_selecionada = cleaned_data.get("versao")
        build_selecionado = cleaned_data.get("build")
        if build_selecionado and (
            versao_selecionada is None
            or build_selecionado.versao_id != versao_selecionada.pk
        ):
            self.add_error(
                "build",
                "O build deve pertencer à versão selecionada no chamado.",
            )
        return cleaned_data


class ResponsavelChamadoForm(forms.ModelForm):
    atribuido_para = ResponsavelChoiceField(
        queryset=usuario.objects.none(),
        label="Novo responsável",
    )

    class Meta:
        model = chamado
        fields = ("atribuido_para",)
        labels = {"atribuido_para": "Novo responsável"}

    def __init__(self, *args, perfil, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["atribuido_para"].queryset = usuario.objects.filter(
            time=perfil.time
        ).order_by("nome", "sobrenome")
        self.fields["atribuido_para"].empty_label = "Selecione um responsável"


class PlanoTesteForm(forms.ModelForm):
    objetivo = forms.CharField(
        label="Objetivo",
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Descreva o objetivo deste plano de teste",
            }
        ),
    )
    escopo = forms.CharField(
        label="Escopo (caso de uso)",
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": "Descreva o caso de uso coberto pelo plano",
            }
        ),
    )

    class Meta:
        model = planoteste
        fields = ("nome", "objetivo", "escopo")
        labels = {"nome": "Nome do plano"}
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Regressão do login"}),
        }


class CasoTesteForm(forms.ModelForm):
    class Meta:
        model = casoteste
        fields = (
            "nome",
            "descricao",
            "resultado_esperado",
        )
        labels = {
            "nome": "Nome do caso",
            "descricao": "Passos para execução",
            "resultado_esperado": "Resultado esperado",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: Login com dados válidos"}),
            "descricao": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Informe os passos para executar"}
            ),
            "resultado_esperado": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Descreva o resultado esperado"}
            ),
        }


class ExecucaoTesteForm(forms.ModelForm):
    class Meta:
        model = ExecucaoTeste
        fields = ("build", "status", "resultado_obtido", "observacao")
        labels = {
            "build": "Build testado",
            "status": "Resultado da execução",
            "resultado_obtido": "Resultado obtido",
            "observacao": "Observação / justificativa",
        }
        help_texts = {
            "observacao": (
                "Obrigatória para aprovação com ressalvas ou reprovação."
            ),
        }
        widgets = {
            "status": forms.RadioSelect(
                attrs={"class": "execution-outcome-radio"}
            ),
            "resultado_obtido": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Descreva o resultado observado neste build",
                }
            ),
            "observacao": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": (
                        "Explique as ressalvas ou justifique a reprovação"
                    ),
                }
            ),
        }

    def __init__(self, *args, build_atribuido, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["build"].queryset = build.objects.filter(
            pk=build_atribuido.pk
        )
        self.fields["build"].initial = build_atribuido.pk
        self.fields["build"].disabled = True

    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get("status")
        observacao = (cleaned_data.get("observacao") or "").strip()
        if (
            status
            in {
                casoteste.STATUS_APROVADO_COM_RESSALVAS,
                casoteste.STATUS_REPROVADO,
            }
            and not observacao
        ):
            self.add_error(
                "observacao",
                "Informe a observação ou justificativa para este resultado.",
            )
        return cleaned_data


class EventoChamadoForm(forms.ModelForm):
    class Meta:
        model = historico
        fields = ("descricao_alteracao",)
        labels = {"descricao_alteracao": "Descrição do evento"}
        widgets = {
            "descricao_alteracao": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Descreva o evento ou observação do chamado",
                }
            ),
        }


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        clean_file = super().clean
        if isinstance(data, (list, tuple)):
            if not data:
                return clean_file(None, initial)
            return [clean_file(item, initial) for item in data]

        cleaned_file = clean_file(data, initial)
        return [cleaned_file] if cleaned_file else []


class EvidenciaTesteForm(forms.ModelForm):
    arquivo = MultipleFileField(
        label="Arquivos ou capturas de tela",
        help_text="Selecione uma ou mais imagens/arquivos para anexar.",
        widget=MultipleFileInput(
            attrs={"accept": "image/*,.pdf,.txt,.csv,.log,.zip"}
        ),
    )

    class Meta:
        model = evidencia
        fields = ("descricao", "arquivo")
        labels = {
            "descricao": "Descrição da evidência",
        }
        widgets = {
            "descricao": forms.TextInput(
                attrs={"placeholder": "Ex.: Captura do resultado após executar o caso"}
            ),
        }
