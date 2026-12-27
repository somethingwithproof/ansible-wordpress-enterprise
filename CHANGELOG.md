<!--
SPDX-FileCopyrightText: 2025 Thomas Vincent
SPDX-License-Identifier: MIT
-->

# Changelog

## [Unreleased]

- Retry downloads of WP-CLI, repository keys and the Remi repository package, so
  that a brief server error no longer stops a run. The optional WP-CLI bash
  completion is retried too, and still does not stop a run if it stays missing.
- Remove a request for WordPress salts from wordpress.org. The role never used
  the response; it generates its own keys.
- Install `wordpress_custom_plugins` and `wordpress_custom_themes` in a normal
  run. The role accepted both lists but ignored them. Both are empty by default;
  review them before upgrading if you have set them. The validation phase now
  rejects entries without an `https://` source URL that ends in `.zip`, names that
  the standard lists also contain, and more than one active custom theme. Installed items are not replaced unless `force` is set.
- Treat entries in `wordpress_plugins` and `wordpress_themes` without `state` as
  present. They passed validation, then stopped the run during installation.
- Add HTTP and HTTPS contracts for Ubuntu 26.04/PHP 8.5, Debian 13/PHP 8.4,
  and Rocky Linux 10/PHP 8.3 while retaining Ubuntu 24.04 LTS and Enterprise
  Linux 9 with PHP 8.3.
- Select native PHP defaults and reject untested OS/PHP combinations before
  changing packages. Use native PHP packages on EL10 without Remi modules.
- PHP 7.4, 8.0, and 8.1 remain rejected after their upstream security support
  ended. The native PHP default now follows the tested operating-system pair.
- Use Ansible 15 and ansible-core 2.22 on Python 3.13 and 3.14 controllers.
  Python 3.12 controllers continue to use Ansible 14 and ansible-core 2.21.
- Reject platforms outside
  `meta/platform_support.yml`. These are breaking changes and require the next major role
  release. Existing deployments must plan their PHP migration; the role does
  not remove older PHP-FPM installations automatically.

## 2.22.1 — 2026-10-06

- Add complete SPDX headers, REUSE annotations and CI license-coverage checks.
- Restrict service logs/caches and private security files to their owner/group.
- Verify logging and private directory permissions in the two-platform contract.
- Create private logs before configuring services, persist slow-query settings
  across database restarts, and rotate only the configured database log file.
- Give the private WordPress log directory a single owner and keep a stable
  verification snapshot so unchanged deployments remain idempotent.
- Verify Dependabot's immutable PR author ID before merging.
- Run core CI on GitHub-hosted Ubuntu 24.04 with Docker, independently of the
  legacy shared self-hosted runner queue.
- Resolve baseline shell findings and document reviewed public asset/test fixtures.
- Remove obsolete documentation superseded by README and TESTING.

## 2.22.0 — 2026-10-06

Verified certificate preparation, real HTTPS contracts and SemVer role archives/DEB/RPM releases.

Documentation includes migration, installation, release checks, SVG project branding and operational diagrams.

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-01-24

### Added

#### Core Features
- Multi-platform support (Ubuntu, RHEL, Rocky, Debian, CentOS)
- Web server options (Nginx with FastCGI, Apache with mod_php/PHP-FPM)
- PHP support (7.4, 8.0, 8.1, 8.2, 8.3)
- Database engines (MySQL 8.0+, MariaDB 10.6+, Percona Server 8.0+)
- External database support (AWS RDS, GCP Cloud SQL, Azure Database)

#### Enterprise Features
- High availability with load balancer integration
- Database clustering (Galera, Group Replication)
- Shared storage support (NFS, GlusterFS, Object Storage)
- Session persistence
- SSL/TLS with Let's Encrypt or custom certificates
- Web Application Firewall (ModSecurity)
- Fail2ban with WordPress-specific rules
- Security headers (HSTS, CSP, X-Frame-Options)
- File integrity monitoring
- Automated security updates
- SELinux/AppArmor support

#### Performance
- Redis/Memcached object caching
- FastCGI/proxy caching
- CDN integration (Cloudflare, CloudFront, Fastly)
- Image optimization (WebP, AVIF)
- Database query optimization
- HTTP/2 with Server Push
- Brotli compression

#### Monitoring & Logging
- Comprehensive logging (access, error, slow query)
- Health checks and uptime monitoring
- Performance metrics collection
- Log aggregation support
- Alert notifications

#### Cloud Provider Integration
- **AWS**: EC2, RDS/Aurora, ElastiCache, S3, CloudFront, Route53, SES
- **Google Cloud**: Compute Engine, Cloud SQL, Memorystore, Cloud Storage, Cloud CDN
- **Microsoft Azure**: VMs, Azure Database, Azure Cache, Blob Storage, Azure CDN
- **DigitalOcean**: Droplets, Managed Database, Spaces, CDN
- **Cloudflare**: DNS, CDN, DDoS Protection, Workers, Page Rules
- **Oracle Cloud**: Compute, Autonomous Database, Object Storage

#### Example Configurations
- `examples/aws-compatible.yml` - AWS deployment
- `examples/google-cloud-platform.yml` - GCP deployment
- `examples/microsoft-azure.yml` - Azure deployment
- `examples/cloudflare-only.yml` - Cloudflare integration
- `examples/oracle-cloud.yml` - Oracle Cloud deployment
- `examples/multi-cloud-ha.yml` - Multi-cloud HA setup
- `examples/production-wordpress.yml` - Production configuration
- `examples/local-development.yml` - Local development setup

#### Testing
- Molecule testing framework
- Docker-based testing
- Pre-commit hooks
- ansible-lint configuration
- yamllint configuration
- CI/CD pipeline with GitHub Actions

#### Documentation
- Comprehensive README (1165+ lines)
- Cloud provider configuration guides
- Security hardening documentation
- Performance tuning guides
- High availability setup
- Monitoring and logging setup
- Backup and disaster recovery procedures
- Troubleshooting guide
- Contributing guidelines
- Security policy

#### Tasks
- `tasks/prerequisites.yml` - System prerequisites
- `tasks/repositories.yml` - Package repositories
- `tasks/php.yml` - PHP installation and configuration
- `tasks/webserver_nginx.yml` - Nginx configuration
- `tasks/webserver_apache.yml` - Apache configuration
- `tasks/database.yml` - Database setup
- `tasks/wordpress_install.yml` - WordPress installation
- `tasks/wordpress_configure.yml` - WordPress configuration
- `tasks/plugins.yml` - Plugin management
- `tasks/themes.yml` - Theme management
- `tasks/caching.yml` - Caching configuration
- `tasks/ssl.yml` - SSL/TLS setup
- `tasks/security.yml` - Security hardening
- `tasks/firewall.yml` - Firewall configuration
- `tasks/fail2ban.yml` - Fail2ban setup
- `tasks/monitoring.yml` - Monitoring setup
- `tasks/backups.yml` - Backup configuration
- `tasks/validate.yml` - Configuration validation
- `tasks/verify.yml` - Installation verification

#### Variables
- 200+ configurable variables
- OS-specific variables (Debian, RedHat)
- Comprehensive defaults in `defaults/main.yml`
- Ansible Vault integration for secrets

### Infrastructure as Code
- Docker Compose configuration for development
- Molecule scenarios for testing
- Pre-commit hooks for code quality
- GitHub Actions CI workflow

### Security
- Security policy documented in SECURITY.md
- Secrets management guidelines
- SSL/TLS best practices
- Database security configuration
- WordPress security hardening
- File permission management
- Fail2ban configuration
- ModSecurity WAF rules

### Quality Assurance
- Comprehensive linting (ansible-lint, yamllint)
- Automated testing with Molecule
- Multi-platform testing
- CI/CD integration
- Code review process

[Unreleased]: https://github.com/somethingwithproof/ansible-wordpress-enterprise/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/somethingwithproof/ansible-wordpress-enterprise/releases/tag/v1.0.0
