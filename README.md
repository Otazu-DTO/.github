# .github

Repositorio de **ficheros de comunidad por defecto** de la organización
[OTAZU](https://github.com/Otazu-DTO).

GitHub usa estos ficheros en cualquier repositorio de la organización que no
tenga el suyo propio, **incluidos los privados**. Cambiar una plantilla aquí la
cambia en todos los proyectos de golpe.

## Contenido

| Ruta | Para qué sirve |
| ---- | -------------- |
| `profile/README.md` | Portada pública de la organización. |
| `SECURITY.md` | Canal y procedimiento para reportar vulnerabilidades. |
| `CONTRIBUTING.md` | Modelo de ramas, commits y pull requests. |
| `.github/PULL_REQUEST_TEMPLATE.md` | Checklist por defecto de los PR. |
| `.github/workflows/backmerge.yml` | Workflow reutilizable de back merge. |
| `.github/workflows/secret-scan.yml` | Workflow reutilizable de gitleaks. |
| `.github/workflows/dependency-scan.yml` | Workflow reutilizable de npm audit y OSV-Scanner. |
| `scripts/` | Lógica del back merge y sus pruebas. |

## Back merge automático

Tras un hotfix, prepara la PR que lleva `main` a `develop`. **Nunca fusiona**: eso lo
hace una persona, con merge commit.

| Situación | Qué hace |
| --------- | -------- |
| `develop` ya lo tiene todo | Nada. |
| Sin conflictos, o solo la versión del `Makefile` y `CHANGELOG.md` | Abre la PR. Se conserva la versión de `develop` y se añade la sección del hotfix. |
| Cualquier otro conflicto, o `develop` con una versión igual o menor | Falla y explica el motivo en el resumen. |

Para usarlo, un job más en el workflow de despliegue, detrás del que publica la release:

```yaml
  backmerge:
    needs: release
    permissions:
      contents: read
      id-token: write
    uses: Otazu-DTO/.github/.github/workflows/backmerge.yml@vX.Y.Z # última versión
    with:
      client-id: ${{ vars.BACKMERGE_APP_CLIENT_ID }}
```

### La GitHub App

El workflow actúa como una GitHub App y se identifica por OIDC: no hay ninguna clave
privada que guardar. La App debe ser **privada**, propiedad de `Otazu-DTO`, sin webhook y
con escritura en *Contents*, *Pull requests* y *Workflows*. No se añade al bypass de los
rulesets.

Para dar de alta un repo:

1. Instalar la App en ese repo.
2. Darle acceso a la variable de organización `BACKMERGE_APP_CLIENT_ID`.
3. En la App, *Credentials* → *Workload federation* → *New policy*: el repo, el workflow
   que contiene el job (por ejemplo `.github/workflows/deploy.yml`), la rama `main` y solo
   el evento `push`.

Cada política vale para un workflow de un repo, y una App admite 10. Los repos de otras
organizaciones no pueden usarla. OIDC para GitHub Apps está en *public preview*.

## Escaneos de seguridad

Cada repo decide cuándo se ejecutan; aquí vive lo que hacen. Se llaman por **tag**, no
por `@main`, para que un cambio no llegue a todos los repos a la vez. Dependabot propone
la subida de versión.

```yaml
jobs:
  secretos:
    uses: Otazu-DTO/.github/.github/workflows/secret-scan.yml@v1.0.0

  dependencias:
    permissions:
      contents: read
      packages: read
      security-events: write
    uses: Otazu-DTO/.github/.github/workflows/dependency-scan.yml@v1.0.0
    with:
      paquetes: backend frontend # valor por defecto
```

- `secret-scan` necesita un `.gitleaks.toml` en la raíz del repo, y `dependency-scan`, un `.nvmrc`.
- El check se llama `<job del repo> / <job de aquí>`, por ejemplo `secretos / gitleaks`.
  Si cambia cualquiera de los dos nombres, hay que actualizar el ruleset `ci-obligatorio`.

## Reglas

- El repositorio debe seguir siendo **público**: GitHub solo hereda los
  ficheros de comunidad desde un `.github` público.
- Si un proyecto necesita una plantilla distinta, la define en su propio
  repositorio y esta se ignora para ese proyecto.
- Los cambios se hacen por pull request, como en el resto de repositorios.
- `CODEOWNERS` **no** se hereda: cada repositorio debe tener el suyo.
