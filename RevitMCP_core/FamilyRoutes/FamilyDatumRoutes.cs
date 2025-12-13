using System;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class FamilyDatumRoute
    {
        public static object CreateReferencePlane(Document doc, JObject data)
        {
            // 1. Safety Check
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Reference Planes can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Ref Plane"))
            {
                t.Start();

                try
                {
                    // 2. Parse Inputs
                    // Expecting: "start_point": [x,y,z], "end_point": [x,y,z], "name": "Left"
                    JArray startArr = (JArray)data["start_point"];
                    JArray endArr = (JArray)data["end_point"];
                    string name = data["name"]?.ToString() ?? "";

                    XYZ p1 = new XYZ((double)startArr[0], (double)startArr[1], (double)startArr[2]);
                    XYZ p2 = new XYZ((double)endArr[0], (double)endArr[1], (double)endArr[2]);

                    // 3. Create the Reference Plane
                    // NewReferencePlane args: (BubbleEnd, FreeEnd, CutVector, View)
                    // CutVector = XYZ.BasisZ creates a vertical plane standing on the XY grid.
                    // View = doc.ActiveView ensures it appears in the current view (like Ref Level).

                    ReferencePlane refPlane = doc.FamilyCreate.NewReferencePlane(
                        p1,
                        p2,
                        XYZ.BasisZ,
                        doc.ActiveView
                    );

                    // 4. Set Name (Optional)
                    if (!string.IsNullOrEmpty(name))
                    {
                        refPlane.Name = name;
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Created Reference Plane: {name}",
                        elementId = refPlane.Id.ToString() // Use .Value.ToString() for Revit 2024+
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create Reference Plane: " + ex.Message };
                }
            }
        }
    }
}