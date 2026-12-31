"""``splent feature:attendance bring``: who was there, from the other places."""

import click


@click.command("bring")
def bring():
    """Bring who was at each thing of this period from the places that know."""
    from splent_io.splent_feature_attendance.services import AttendanceService

    new, gone, wrong = AttendanceService().bring_all()
    click.echo(f"  {new} new, {gone} taken off.")
    for reason in wrong:
        click.echo(f"  {reason}", err=True)
    if wrong:
        raise SystemExit(1)


cli_commands = [bring]
