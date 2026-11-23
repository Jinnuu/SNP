from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from meals.models import DietMenu
from .services.job_queue import enqueue_after_menu_save


@receiver(post_save, sender=DietMenu, dispatch_uid='snp.forecast.menu.saved')
@receiver(post_delete, sender=DietMenu, dispatch_uid='snp.forecast.menu.deleted')
def menu_changed(sender, instance, using, **kwargs):
    if not kwargs.get('raw', False):
        enqueue_after_menu_save(instance.diet_plan_id, using)
