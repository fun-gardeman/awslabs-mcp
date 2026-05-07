# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for cross-account support in CloudWatch Metrics tools."""

import pytest
from awslabs.cloudwatch_mcp_server.cloudwatch_metrics.models import (
    Dimension,
    GetMetricDataResponse,
)
from awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools import CloudWatchMetricsTools
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, Mock, patch


class TestCrossAccountMetrics:
    """Tests for cross-account metric data retrieval via OAM."""

    @pytest.fixture
    def cloudwatch_metrics_tools(self):
        """Create CloudWatchMetricsTools instance."""
        with patch('awslabs.cloudwatch_mcp_server.aws_common.Session'):
            return CloudWatchMetricsTools()

    @pytest.fixture
    def ctx(self):
        """Create mock context."""
        ctx = AsyncMock()
        ctx.error = AsyncMock()
        return ctx

    @pytest.mark.asyncio
    async def test_get_metric_data_with_account_id_standard_query(
        self, ctx, cloudwatch_metrics_tools
    ):
        """Test that account_id is included in standard MetricDataQuery when provided."""
        mock_client = MagicMock()
        mock_client.get_metric_data.return_value = {
            'MetricDataResults': [
                {
                    'Id': 'm1',
                    'Label': 'CPUUtilization',
                    'StatusCode': 'Complete',
                    'Timestamps': [datetime(2023, 1, 1, 0, 0, 0)],
                    'Values': [10.5],
                }
            ],
        }
        with patch(
            'awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools.get_aws_client',
            return_value=mock_client,
        ):
            result = await cloudwatch_metrics_tools.get_metric_data(
                ctx,
                namespace='AWS/EC2',
                metric_name='CPUUtilization',
                start_time=datetime(2023, 1, 1, 0, 0, 0),
                end_time=datetime(2023, 1, 1, 1, 0, 0),
                dimensions=[Dimension(name='InstanceId', value='i-1234567890abcdef0')],
                statistic='AVG',
                target_datapoints=60,
                account_id='123456789012',
            )

            mock_client.get_metric_data.assert_called_once()
            call_args = mock_client.get_metric_data.call_args[1]
            query = call_args['MetricDataQueries'][0]

            # Verify AccountId is included in the query
            assert 'AccountId' in query
            assert query['AccountId'] == '123456789012'
            assert 'MetricStat' in query
            assert isinstance(result, GetMetricDataResponse)

    @pytest.mark.asyncio
    async def test_get_metric_data_without_account_id_standard_query(
        self, ctx, cloudwatch_metrics_tools
    ):
        """Test that AccountId is NOT included when account_id is not provided."""
        mock_client = MagicMock()
        mock_client.get_metric_data.return_value = {
            'MetricDataResults': [
                {
                    'Id': 'm1',
                    'Label': 'CPUUtilization',
                    'StatusCode': 'Complete',
                    'Timestamps': [datetime(2023, 1, 1, 0, 0, 0)],
                    'Values': [10.5],
                }
            ],
        }
        with patch(
            'awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools.get_aws_client',
            return_value=mock_client,
        ):
            result = await cloudwatch_metrics_tools.get_metric_data(
                ctx,
                namespace='AWS/EC2',
                metric_name='CPUUtilization',
                start_time=datetime(2023, 1, 1, 0, 0, 0),
                end_time=datetime(2023, 1, 1, 1, 0, 0),
                dimensions=[Dimension(name='InstanceId', value='i-1234567890abcdef0')],
                statistic='AVG',
                target_datapoints=60,
            )

            mock_client.get_metric_data.assert_called_once()
            call_args = mock_client.get_metric_data.call_args[1]
            query = call_args['MetricDataQueries'][0]

            # Verify AccountId is NOT included in the query
            assert 'AccountId' not in query
            assert isinstance(result, GetMetricDataResponse)

    @pytest.mark.asyncio
    async def test_get_metric_data_with_account_id_metrics_insights_query(
        self, ctx, cloudwatch_metrics_tools
    ):
        """Test that account_id is included in Metrics Insights query when provided."""
        mock_client = MagicMock()
        mock_client.get_metric_data.return_value = {
            'MetricDataResults': [
                {
                    'Id': 'm1',
                    'Label': 'Average(CPUUtilization)',
                    'StatusCode': 'Complete',
                    'Timestamps': [datetime(2023, 1, 1, 0, 0, 0)],
                    'Values': [10.5],
                }
            ],
        }
        with patch(
            'awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools.get_aws_client',
            return_value=mock_client,
        ):
            result = await cloudwatch_metrics_tools.get_metric_data(
                ctx,
                namespace='AWS/EC2',
                metric_name='CPUUtilization',
                start_time=datetime(2023, 1, 1, 0, 0, 0),
                end_time=datetime(2023, 1, 1, 1, 0, 0),
                schema_dimension_keys=['InstanceId'],
                group_by_dimension='InstanceId',
                statistic='AVG',
                target_datapoints=60,
                account_id='123456789012',
            )

            mock_client.get_metric_data.assert_called_once()
            call_args = mock_client.get_metric_data.call_args[1]
            query = call_args['MetricDataQueries'][0]

            # Verify AccountId is included in the Metrics Insights query
            assert 'AccountId' in query
            assert query['AccountId'] == '123456789012'
            assert 'Expression' in query
            assert isinstance(result, GetMetricDataResponse)

    @pytest.mark.asyncio
    async def test_analyze_metric_with_account_id(self, ctx, cloudwatch_metrics_tools):
        """Test that analyze_metric passes account_id through to get_metric_data."""
        with patch(
            'awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools.get_aws_client'
        ) as mock_get_client:
            mock_cloudwatch = Mock()
            mock_get_client.return_value = mock_cloudwatch

            mock_cloudwatch.get_metric_data.return_value = {
                'MetricDataResults': [
                    {
                        'Id': 'm1',
                        'Label': 'CPUUtilization',
                        'Timestamps': [datetime(2023, 1, 1, i) for i in range(5)],
                        'Values': [10.0 + i for i in range(5)],
                        'StatusCode': 'Complete',
                    }
                ]
            }

            result = await cloudwatch_metrics_tools.analyze_metric(
                ctx,
                namespace='AWS/EC2',
                metric_name='CPUUtilization',
                dimensions=[Dimension(name='InstanceId', value='i-test123')],
                account_id='123456789012',
            )

            # Verify get_metric_data was called with AccountId in the query
            mock_cloudwatch.get_metric_data.assert_called_once()
            call_args = mock_cloudwatch.get_metric_data.call_args[1]
            query = call_args['MetricDataQueries'][0]
            assert 'AccountId' in query
            assert query['AccountId'] == '123456789012'

    @pytest.mark.asyncio
    async def test_analyze_metric_without_account_id(self, ctx, cloudwatch_metrics_tools):
        """Test that analyze_metric does not include AccountId when not provided."""
        with patch(
            'awslabs.cloudwatch_mcp_server.cloudwatch_metrics.tools.get_aws_client'
        ) as mock_get_client:
            mock_cloudwatch = Mock()
            mock_get_client.return_value = mock_cloudwatch

            mock_cloudwatch.get_metric_data.return_value = {
                'MetricDataResults': [{'Values': [], 'Timestamps': []}]
            }

            result = await cloudwatch_metrics_tools.analyze_metric(
                ctx,
                namespace='AWS/EC2',
                metric_name='CPUUtilization',
                dimensions=[],
            )

            mock_cloudwatch.get_metric_data.assert_called_once()
            call_args = mock_cloudwatch.get_metric_data.call_args[1]
            query = call_args['MetricDataQueries'][0]
            assert 'AccountId' not in query
