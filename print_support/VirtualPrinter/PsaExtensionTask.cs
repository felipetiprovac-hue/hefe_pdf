using System.Threading;
using Windows.ApplicationModel.Background;
using Windows.Graphics.Printing.PrintSupport;

namespace HefePdf.PrintSupport.VirtualPrinter;

public sealed class PsaExtensionTask : IBackgroundTask
{
    public void Run(IBackgroundTaskInstance task)
    {
        BackgroundTaskDeferral? deferral = task?.GetDeferral();
        if (task is null || deferral is null)
        {
            return;
        }

        int completed = 0;
        void CompleteOnce()
        {
            if (Interlocked.Exchange(ref completed, 1) == 0)
            {
                deferral.Complete();
            }
        }

        task.Canceled += (_, _) => CompleteOnce();

        try
        {
            if (task.TriggerDetails is not PrintSupportExtensionTriggerDetails details)
            {
                CompleteOnce();
                return;
            }

            details.Session.PrintTicketValidationRequested += (_, args) =>
            {
                using var validationDeferral = args.GetDeferral();
                args.SetPrintTicketValidationStatus(
                    WorkflowPrintTicketValidationStatus.Resolved);
            };
            details.Session.Start();
        }
        catch
        {
            CompleteOnce();
        }
    }
}
