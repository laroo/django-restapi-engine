# Changelog

## v0.3.0 (2026-12-29)

### Added

* Support for Django 5.2, 6.0 & 6.1
* Support for Python 3.12 - 3.15
* Tests for list, get, create, update and delete
* GitHub Actions: test matrix, automatic version tag and publishing to PyPI

### Fixed

* `obj.delete()` raised a `TypeError` on Django 5.2 and later

### Removed

* Dropped support for Python 3.9 & 3.10
* Dropped support for Django 3.2, 4.0 & 4.1

## v0.2.0 (2024-12-11)

### Added

* Support for Django 4.2

### Removed

* Dropped support for Python 3.7 & 3.8

## v0.1.5 (2023-03-09)

### Added

* Support for Django 4.0 & 4.1
* Added pytest

## v0.1.4 (2023-01-23)

### Changed

* Updated README

## v0.1.3 (2023-01-23)

First release on PyPI

### Added

* Hatch as build system

## v0.1.2 (2023-01-18)

### Added

* Example project: sorting and offset/limit
* pre-commit hooks

### Fixed

* The engine referred to a compiler module that did not exist

### Removed

* Unused functions in the engine

## v0.1.1 (2023-01-18)

### Changed

* Updated README

## v0.1.0 (2023-01-17)

### Added

* Database engine with list, count, get, insert, update and delete
* Example project
