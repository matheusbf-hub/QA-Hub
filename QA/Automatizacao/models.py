from django.db import models

class teste(models.Model):
    
    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    time = models.ForeignKey('Core.Time', on_delete=models.CASCADE, related_name='testes')
    data_criacao = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey('Core.usuario', on_delete=models.CASCADE, related_name='testes_criados', auto_created=True)
    modulo = models.ForeignKey('Core.module', on_delete=models.CASCADE, related_name='testes')
    açao = models.ForeignKey('Core.acao', on_delete=models.CASCADE, related_name='testes')

    def __str__(self):
        return f"Teste: {self.nome} - {self.descricao}"

class PlanoTeste(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    teste = models.ForeignKey(teste, on_delete=models.CASCADE, related_name='planos_teste')
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    data_criacao = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey('Core.usuario', on_delete=models.CASCADE, related_name='automatizacao_planos_teste_criados', auto_created=True)

    def __str__(self):
        return f"Plano de Teste: {self.nome} - {self.descricao}"

class CasoTeste(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    plano_teste = models.ForeignKey(PlanoTeste, on_delete=models.CASCADE, related_name='casos_teste')
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    resultado_esperado = models.TextField()
    resultado_obtido = models.TextField(null=True, blank=True)
    status = models.BooleanField(default=False)
    data_criacao = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey('Core.usuario', on_delete=models.CASCADE, related_name='automatizacao_casos_teste_criados', auto_created=True)

    def __str__(self):
        return f"Caso de Teste: {self.nome} - {self.descricao}"

class resultado_teste(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    caso_teste = models.ForeignKey(CasoTeste, on_delete=models.CASCADE, related_name='resultados_teste')
    resultado_obtido = models.TextField()
    status = models.BooleanField(default=False)
    data_execucao = models.DateTimeField(auto_now_add=True)
    executado_por = models.ForeignKey('Core.usuario', on_delete=models.CASCADE, related_name='resultados_teste_executados', auto_created=True)

    def __str__(self):
        return f"Resultado do Teste: {self.caso_teste.nome} - {self.resultado_obtido}"

class log(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    resultado_teste = models.ForeignKey(resultado_teste, on_delete=models.CASCADE, related_name='logs')
    descricao = models.TextField()
    data_criacao = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey('Core.usuario', on_delete=models.CASCADE, related_name='logs_criados', auto_created=True)

    def __str__(self):
        return f"Log: {self.resultado_teste.caso_teste.nome} - {self.descricao}"