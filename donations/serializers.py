from rest_framework import serializers

from donations.models import Donation


class DonationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Donation
        fields = [
            'id',
            'amount',
            'currency',
            'status',
            'payment_reference',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'status',
            'payment_reference',
            'created_at',
            'updated_at',
        ]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Сума пожертви повинна бути більшою за нуль.'
            )

        if value > 100000:
            raise serializers.ValidationError(
                'Максимальна сума пожертви — 100000.'
            )

        return value
