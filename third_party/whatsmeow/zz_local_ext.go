package whatsmeow

// Local extensions added for this project (whatsapp-mcp).
// These wrap internal Mex mutations/queries that whatsmeow defines but does
// not expose publicly: newsletter update, newsletter subscribers and
// recommended newsletters.

import (
	"context"
	"encoding/json"

	"go.mau.fi/whatsmeow/types"
)

type UpdateNewsletterParams struct {
	Name        string `json:"name,omitempty"`
	Description string `json:"description,omitempty"`
}

// UpdateNewsletter edits the name/description of an existing channel.
func (cli *Client) UpdateNewsletter(ctx context.Context, jid types.JID, params UpdateNewsletterParams) (*types.NewsletterMetadata, error) {
	updates := map[string]any{}
	if params.Name != "" {
		updates["name"] = params.Name
	}
	if params.Description != "" {
		updates["description"] = params.Description
	}
	resp, err := cli.sendMexIQ(ctx, mutationUpdateNewsletter, map[string]any{
		"newsletter_id": jid.String(),
		"updates":       updates,
	})
	if err != nil {
		return nil, err
	}
	var respData struct {
		Newsletter *types.NewsletterMetadata `json:"xwa2_newsletter_update"`
	}
	if err = json.Unmarshal(resp, &respData); err != nil {
		return nil, err
	}
	return respData.Newsletter, nil
}

// GetNewsletterSubscribers lists subscribers of a channel (owner view).
func (cli *Client) GetNewsletterSubscribers(ctx context.Context, jid types.JID, count int) (json.RawMessage, error) {
	if count <= 0 {
		count = 50
	}
	return cli.sendMexIQ(ctx, queryNewsletterSubscribers, map[string]any{
		"input": map[string]any{
			"newsletter_id": jid.String(),
			"count":         count,
		},
	})
}

// GetRecommendedNewsletters lists channels recommended for the account's country.
func (cli *Client) GetRecommendedNewsletters(ctx context.Context, countryCodes []string, limit int) (json.RawMessage, error) {
	if limit <= 0 {
		limit = 20
	}
	return cli.sendMexIQ(ctx, queryRecommendedNewsletters, map[string]any{
		"input": map[string]any{
			"limit":        limit,
			"country_codes": countryCodes,
		},
	})
}
