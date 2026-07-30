using System.Threading;
using Windows.ApplicationModel.Background;
using Windows.Foundation;
using Windows.Graphics.Printing.Workflow;
using Windows.Storage;
using Windows.Storage.Streams;

namespace HefePdf.PrintSupport.VirtualPrinter;

public sealed class PsaVirtualPrinterTask : IBackgroundTask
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
            if (task.TriggerDetails is not PrintWorkflowVirtualPrinterTriggerDetails details)
            {
                CompleteOnce();
                return;
            }

            PrintWorkflowVirtualPrinterSession session = details.VirtualPrinterSession;
            session.VirtualPrinterDataAvailable += async (_, args) =>
            {
                await ProcessJobAsync(args);
                CompleteOnce();
            };
            session.Start();
        }
        catch
        {
            CompleteOnce();
        }
    }

    private static async Task ProcessJobAsync(
        PrintWorkflowVirtualPrinterDataAvailableEventArgs args)
    {
        StorageFile? partialFile = null;
        PrintWorkflowSubmittedStatus status = PrintWorkflowSubmittedStatus.Failed;

        try
        {
            if (!string.Equals(
                    args.SourceContent.ContentType,
                    "application/oxps",
                    StringComparison.OrdinalIgnoreCase))
            {
                return;
            }

            string token = Guid.NewGuid().ToString("N");
            partialFile = await ApplicationData.Current.LocalFolder.CreateFileAsync(
                $"hefe-print-{token}.partial",
                CreationCollisionOption.FailIfExists);

            using (IRandomAccessStream output = await partialFile.OpenAsync(
                       FileAccessMode.ReadWrite))
            using (IOutputStream convertedOutput = output.GetOutputStreamAt(0))
            {
                PrintWorkflowPdlConverter converter = args.GetPdlConverter(
                    PrintWorkflowPdlConversionType.XpsToPdf);
                await converter.ConvertPdlAsync(
                    args.GetJobPrintTicket(),
                    args.SourceContent.GetInputStream(),
                    convertedOutput);
                await convertedOutput.FlushAsync();
            }

            await partialFile.RenameAsync(
                $"hefe-print-{token}.pdf",
                NameCollisionOption.FailIfExists);
            status = PrintWorkflowSubmittedStatus.Succeeded;
        }
        catch
        {
            if (partialFile is not null)
            {
                try
                {
                    await partialFile.DeleteAsync(StorageDeleteOption.PermanentDelete);
                }
                catch
                {
                    // A limpeza é apenas de melhor esforço.
                }
            }
        }
        finally
        {
            args.CompleteJob(status);
        }
    }
}
