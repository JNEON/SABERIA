
"""Repositorio de fuentes y paquetes de preguntas."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from saberia.persistence.models.questions import (
    QuestionPackage,
    QuestionSource,
)


class PackageConflictError(ValueError):
    """Indica que una versión existente tiene otro contenido."""


class PackageRepository:
    """Gestiona fuentes y paquetes versionados."""

    @staticmethod
    def get_or_create_source(
        session: Session,
        name: str,
        license_code: str,
        license_url: str | None = None,
        attribution_text: str | None = None,
        url: str | None = None,
    ) -> QuestionSource:
        source = session.scalar(
            select(QuestionSource).where(
                QuestionSource.name == name,
                QuestionSource.license_code == license_code,
                QuestionSource.license_url == license_url,
                QuestionSource.attribution_text == attribution_text,
                QuestionSource.url == url,
            )
        )

        if source is None:
            source = QuestionSource(
                name=name,
                license_code=license_code,
                license_url=license_url,
                attribution_text=attribution_text,
                url=url,
            )
            session.add(source)
            session.flush()

        return source

    @staticmethod
    def get_or_create_package(
        session: Session,
        package_uid: str,
        name: str,
        version: str,
        source_id: int,
        checksum_sha256: str,
    ) -> tuple[QuestionPackage, bool]:
        package = session.scalar(
            select(QuestionPackage).where(
                QuestionPackage.package_uid == package_uid,
                QuestionPackage.version == version,
            )
        )

        if package is not None:
            if package.checksum_sha256 != checksum_sha256:
                raise PackageConflictError(
                    "El paquete ya existe con la misma versión, "
                    "pero su contenido es diferente. "
                    "Utiliza una nueva versión."
                )

            return package, False

        package = QuestionPackage(
            package_uid=package_uid,
            name=name,
            version=version,
            source_id=source_id,
            checksum_sha256=checksum_sha256,
        )
        session.add(package)
        session.flush()

        return package, True
