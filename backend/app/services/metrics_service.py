"""
Performance Metrics Service

Tracks performance metrics for various operations
"""

from sqlalchemy.orm import Session
import time
from typing import Dict, Optional
from contextlib import contextmanager
from app.models import PerformanceMetric


class MetricsService:
    """Service for tracking performance metrics"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def record_metric(
        self,
        operation: str,
        duration_seconds: float,
        success: bool = True,
        file_size_bytes: Optional[int] = None,
        error_message: Optional[str] = None,
        context_data: Optional[Dict] = None
    ):
        """Record a performance metric"""
        metric = PerformanceMetric(
            operation=operation,
            duration_seconds=duration_seconds,
            file_size_bytes=file_size_bytes,
            success="success" if success else "error",
            error_message=error_message,
            context_data=context_data or {}
        )
        
        self.db.add(metric)
        self.db.commit()
        return metric
    
    @contextmanager
    def time_operation(
        self,
        operation: str,
        file_size_bytes: Optional[int] = None,
        context_data: Optional[Dict] = None
    ):
        """Context manager to time an operation"""
        start_time = time.time()
        error_message = None
        success = True
        
        try:
            yield
        except Exception as e:
            success = False
            error_message = str(e)
            raise
        finally:
            duration = time.time() - start_time
            self.record_metric(
                operation=operation,
                duration_seconds=duration,
                success=success,
                file_size_bytes=file_size_bytes,
                error_message=error_message,
                context_data=context_data
            )
    
    def get_operation_stats(self, operation: str, days: int = 30) -> Dict:
        """Get statistics for an operation over the last N days"""
        from sqlalchemy import and_
        from datetime import datetime, timedelta
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        metrics = self.db.query(PerformanceMetric).filter(
            and_(
                PerformanceMetric.operation == operation,
                PerformanceMetric.created_at >= cutoff_date
            )
        ).all()
        
        if not metrics:
            return {"operation": operation, "count": 0}
        
        durations = [m.duration_seconds for m in metrics]
        success_count = len([m for m in metrics if m.success == "success"])
        
        return {
            "operation": operation,
            "count": len(metrics),
            "success_rate": success_count / len(metrics) * 100,
            "avg_duration": sum(durations) / len(durations),
            "min_duration": min(durations),
            "max_duration": max(durations),
            "total_duration": sum(durations)
        }
    
    def get_all_operations_stats(self, days: int = 30) -> Dict:
        """Get stats for all operations"""
        from sqlalchemy import distinct
        from datetime import datetime, timedelta
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        operations = self.db.query(distinct(PerformanceMetric.operation)).filter(
            PerformanceMetric.created_at >= cutoff_date
        ).all()
        
        stats = {}
        for (operation,) in operations:
            stats[operation] = self.get_operation_stats(operation, days)
        
        return stats