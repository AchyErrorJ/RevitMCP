using System.Collections.Generic;
using Autodesk.Revit.DB;

namespace RevitMCP
{
    public class WarningSwallower : IFailuresPreprocessor
    {
        public FailureProcessingResult PreprocessFailures(FailuresAccessor failuresAccessor)
        {
            IList<FailureMessageAccessor> failures = failuresAccessor.GetFailureMessages();

            foreach (FailureMessageAccessor f in failures)
            {
                // If it's a warning, delete it (suppress it) so the transaction continues
                if (f.GetSeverity() == FailureSeverity.Warning)
                {
                    failuresAccessor.DeleteWarning(f);
                }
                // If it's a critical error, we cannot ignore it. 
                // ProceedWithRollBack ensures we don't leave the model in a corrupt state.
                else
                {
                    return FailureProcessingResult.ProceedWithRollBack;
                }
            }
            return FailureProcessingResult.Continue;
        }
    }
}